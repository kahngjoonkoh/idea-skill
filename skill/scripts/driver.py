#!/usr/bin/env python3
"""Run IDEAgent's own search loop with every model call answered from a file.

IDEAgent's loop, prompts, parsing, gates and archive run unchanged. This script only replaces the
network client: each model call is written to GEN/calls/<id>.prompt.md and the pass stops until
<id>.answer.txt exists. Nothing here calls a model. The answers are written by subagents of the
Claude Code session, one fresh subagent per call. Each pass replays the loop from the start using
the answers on disk, so a run can be stopped and picked up again at any time.

usage: driver.py CONFIG.yaml GEN_DIR IDEAGENT_DIR      one pass; prints PENDING or COMPLETE
       (exit code 3: some answers were unusable; they are listed and moved aside)
"""
import hashlib, json, shutil, sys, threading
from pathlib import Path

if len(sys.argv) != 4:
    sys.exit(__doc__)
TOOL = Path(sys.argv[3]).resolve()
if not (TOOL / "scripts/run_ideagent.py").exists():
    sys.exit(f"no IDEAgent at {TOOL}")
sys.path.insert(0, str(TOOL))
sys.path.insert(0, str(TOOL / "scripts"))

import run_ideagent  # noqa: E402  (IDEAgent's own entry script)
import ideagent.agents as _agents  # noqa: E402
from ideagent.diversity_judge import _first_json as first_json  # noqa: E402
from ideagent.prompts import RELATIVE_NB_SYSTEM  # noqa: E402
from ideagent.quality_eval import SOUNDNESS_EVAL_SYSTEM_PROMPT  # noqa: E402
from ideagent.signature import SIGNATURE_FIELDS, SIGNATURE_SYSTEM  # noqa: E402
from ideagent.utils import load_config  # noqa: E402


# IDEAgent labels each of its parallel soundness votes with a slot number only when its request
# journal is on. Turn that labelling on, so each vote maps to the same answer file on every pass
# (without it the five threads race and the vote order, which later prompts quote, changes).
_agents.checkpoint_journal = lambda: True


class Pending(BaseException):
    """Raised to stop a pass at the first call that cannot be answered yet. Not an Exception, so
    IDEAgent's own `except Exception` handlers cannot swallow it."""


class State:
    def __init__(self, run_dir: Path):
        self.calls = run_dir / "calls"
        self.calls.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.seen: dict[str, int] = {}
        self.pending: list[dict] = []
        self.dirty = False      # a placeholder answer has been returned in this pass
        self.answered = 0

    @staticmethod
    def stage(role: str, system: str) -> tuple[str, bool, str]:
        """(stage name, can be asked alongside its siblings, placeholder answer)"""
        if role == "steno" and system == SIGNATURE_SYSTEM:
            return "signature", True, json.dumps({f: "PLACEHOLDER" for f in SIGNATURE_FIELDS})
        if role == "quality" and system == SOUNDNESS_EVAL_SYSTEM_PROMPT:
            return "soundness", True, '{"rationale": "PLACEHOLDER", "score": 0}'
        if role == "quality" and system == RELATIVE_NB_SYSTEM:
            return "relative_nb", True, '{"winner": "tie", "confidence": "low", "rationale": "PLACEHOLDER"}'
        if role == "quality":
            zero = [{"id": i, "evidence": "PLACEHOLDER", "critic_pressure": "", "score": 0}
                    for i in ("non_obviousness", "mechanism_clarity", "feasibility")]
            return "rubric", True, json.dumps({"rubric_assessment": zero})
        return role, False, ""

    def answer(self, role: str, messages: list[dict], kwargs: dict) -> str:
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        stage, collectable, placeholder = self.stage(role, system)
        rf = kwargs.get("response_format")
        key = hashlib.sha256(json.dumps([role, messages], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
        with self.lock:
            slot = kwargs.get("_checkpoint_slot")
            if slot:
                occ = int(slot[1])
            else:
                occ = self.seen.get(key, 0)
                self.seen[key] = occ + 1
            call_id = f"{stage}-{key}-{occ}"
            ans = self.calls / f"{call_id}.answer.txt"
            if self.dirty and not collectable:
                raise Pending()
            if ans.exists() and ans.read_text().strip():
                self.answered += 1
                return ans.read_text()
            prompt = self.calls / f"{call_id}.prompt.md"
            if not prompt.exists():
                prompt.write_text(render_prompt(messages, rf, ans))
            self.pending.append({"id": call_id, "role": role, "stage": stage, "prompt": str(prompt),
                                 "answer": str(ans), "json": bool(rf),
                                 "required": ((rf or {}).get("json_schema", {}).get("schema", {}).get("required", []))})
            if collectable:
                self.dirty = True
                return placeholder
            raise Pending()


def render_prompt(messages: list[dict], response_format, answer_path: Path) -> str:
    parts = [
        "You are answering ONE model call from an automated research-ideation pipeline.",
        "Everything you need is in this file. Answer as the model that the SYSTEM and USER messages "
        "below address, following them exactly and using only your own knowledge and judgment.",
        f"Write ONLY your answer (no preamble, no notes about this file) to: {answer_path}",
    ]
    if response_format:
        schema = response_format.get("json_schema", {}).get("schema", response_format)
        parts.append("Your answer must be ONE JSON object, with no code fence and no text around it, "
                     "that satisfies this JSON schema:\n" + json.dumps(schema, ensure_ascii=False))
    else:
        parts.append("Your answer is plain prose, exactly as the SYSTEM message asks.")
    out = "\n\n".join(parts)
    for m in messages:
        out += f"\n\n==================== {m['role'].upper()} MESSAGE ====================\n{m['content']}"
    return out + "\n"


class FileAnswerClient:
    def __init__(self, model_id: str, state: State):
        self.model_id, self.state, self.checkpoint_role = model_id, state, ""

    def get_last_response_metadata(self):
        return None

    def generate(self, messages, **kwargs):
        return self.state.answer(self.checkpoint_role, messages, kwargs)

    def generate_many(self, messages, *, n=1, **kwargs):
        return [self.generate(messages, **kwargs) for _ in range(n)]


def check_previous(run_dir: Path) -> list[str]:
    """Validate the answers to the calls the last pass asked for. Bad answers are moved aside."""
    bad, pfile = [], run_dir / "pending.json"
    if not pfile.exists():
        return bad
    for p in json.loads(pfile.read_text()):
        ans = Path(p["answer"])
        if not ans.exists() or not ans.read_text().strip():
            bad.append(f"{p['id']}: no answer file")
            continue
        text = ans.read_text()
        if p["json"]:
            obj = first_json(text)
            missing = [k for k in p["required"] if not isinstance(obj, dict) or k not in obj]
            if obj is None or missing:
                ans.rename(ans.with_suffix(".rejected"))
                bad.append(f"{p['id']}: not valid JSON or missing {missing}")
        elif len(text.strip()) < 80:
            ans.rename(ans.with_suffix(".rejected"))
            bad.append(f"{p['id']}: answer too short")
    return bad


def main():
    cfg_path, run_dir = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    bad = check_previous(run_dir)
    if bad:
        print("BAD ANSWERS (re-ask these, then run again):"); print("\n".join(bad)); sys.exit(3)
    cfg = load_config(cfg_path)
    out_dir = Path(cfg["data"]["output_dir"])
    if run_dir not in out_dir.resolve().parents:
        sys.exit(f"output_dir must be inside {run_dir}, because it is deleted on every pass (got {out_dir})")
    if out_dir.exists():           # every pass rebuilds the outputs from the answers on disk
        shutil.rmtree(out_dir)
    state = State(run_dir)
    run_ideagent.build_client = lambda *, model_id, **_: FileAnswerClient(model_id, state)
    log = (run_dir / "last_pass.log").open("w")
    stdout, sys.stdout = sys.stdout, log
    status = "COMPLETE"
    try:
        run_ideagent.run_config(cfg, cfg_path)
    except Pending:
        status = "PENDING"
    finally:
        sys.stdout = stdout
        log.close()
    if state.dirty or state.pending:
        status = "PENDING"
    (run_dir / "pending.json").write_text(json.dumps(state.pending, indent=1))
    steps = [l for l in (run_dir / "last_pass.log").read_text().splitlines() if l.startswith("[")]
    print(f"{status}: {state.answered} calls answered from disk, {len(state.pending)} waiting, {len(steps)} drafts decided")
    for l in steps[-3:]:
        print("  ", l.strip())
    for p in state.pending:
        print(f"  ASK {p['id']}")


if __name__ == "__main__":
    main()
