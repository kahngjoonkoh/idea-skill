#!/usr/bin/env python3
"""Keep a finished workflow's result in the run folder, and log what it cost and how long it took.

usage: save.py RUN NAME OUTPUT_FILE     the <output-file> named in the workflow's notification -> RUN/NAME.json
       save.py RUN NAME                 only repeat the bookkeeping that follows NAME in a standard run

In a standard run this also does the bookkeeping that follows (collect.py, blind.py, table.py) and says what comes next.
Saving `scan`, `checks` or `second` again adds to what is there; only the results of the same corner or idea are replaced.
Saving `quick` again adds a top-up round.
"""
import json, subprocess, sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
from funnel import costs, read, state

run, name = Path(sys.argv[1]).resolve(), sys.argv[2]
info = read(run / "run.json", {})
standard = info.get("mode") == "standard"


def timing(d: dict, src: Path) -> dict:
    """When the step ran and how long each helper took. estimate.py learns from these."""
    stamp = lambda s: datetime.fromtimestamp(s).astimezone().isoformat(timespec="seconds")
    helpers = [h for h in d.get("workflowProgress") or [] if h.get("type") == "workflow_agent" and h.get("startedAt")]
    if not helpers:
        return {"end": stamp(src.stat().st_mtime)}
    phases = {}
    for h in helpers:
        if h.get("state") == "done" and name != "generate":  # its many small calls run one after the other, so only the whole counts
            p = phases.setdefault(h.get("phaseTitle") or "", {"minutes": [], "tokens": 0})
            p["minutes"].append(round((h.get("durationMs") or 0) / 60000, 1))
            p["tokens"] += h.get("tokens") or 0
    return {"start": stamp(min(h["startedAt"] for h in helpers) / 1000), "end": stamp(max(h["startedAt"] + (h.get("durationMs") or 0) for h in helpers) / 1000), "phases": phases}


def keep(src: Path):
    d = json.loads(src.read_text())
    new, out = d.get("result"), run / f"{name}.json"
    ended = new.get("ended") if isinstance(new, dict) else None
    line = {"step": name, "agents": d.get("agentCount"), "tokens": d.get("totalTokens"), "tool_calls": d.get("totalToolCalls"), "from": src.name, **timing(d, src)}
    if name == "quick" and isinstance(new, dict) and new.get("start"):
        line["top_up"] = True
    if not any(c.get("from") == src.name for c in costs(run)):  # a workflow that stopped early cost something too
        with (run / "costs.jsonl").open("a") as f:
            f.write(json.dumps(line | ({"ended": ended} if ended else {})) + "\n")
    if new is None:
        sys.exit(f"{src} holds no result; see its logs: {d.get('logs')}")
    if ended not in (None, "COMPLETE"):
        sys.exit(f"nothing saved: the workflow ended with {new}")

    old = read(out) if name in ("scan", "checks", "second", "quick") else None
    if name == "quick" and standard:
        new = {"rounds": sorted([r for r in (old or {}).get("rounds", []) if r["start"] != new["start"]] + [new], key=lambda r: r["start"])}
    elif old and name == "scan":
        again = {s["facet"] for s in new["searches"]}
        parts = {k: [r for r in old[k] if r["facet"] not in again] + new[k] for k in ("candidates", "known", "disputed", "searches")}
        have = {s["facet"] for s in parts["searches"]}
        new = {**parts, "missing": [m for m in dict.fromkeys(old["missing"] + new["missing"]) if m not in have]}
    elif old and name == "checks":
        again = {v["id"] for g in new for v in (g.get("verdicts") or [])}
        old = [{**g, "verdicts": [v for v in (g.get("verdicts") or []) if v["id"] not in again]} for g in old]
        new = [g for g in old if g["verdicts"]] + new
    elif old and name == "second":
        again = {c["id"] for c in new["checks"]}
        new = {"checks": [c for c in old["checks"] if c["id"] not in again] + new["checks"]}
    out.write_text(json.dumps(new, indent=1, ensure_ascii=False))
    print(f"saved {out} ({d.get('agentCount')} agents, {d.get('totalTokens')} tokens)")


if len(sys.argv) > 3:
    keep(Path(sys.argv[3]))
if standard:
    here = Path(__file__).parent
    call = lambda script, *a: subprocess.run([sys.executable, str(here / script), str(run), *a], check=True)
    sys.stdout.flush()
    if name == "quick":
        call("collect.py")
    if name in ("quick", "second") and info["checks"] > 1 and not state(run)["top_up"]:
        call("blind.py")  # gives numbers to those that go on now
    if name == "second":
        call("blind.py", "--final")
    if name == "scores":
        call("table.py")
    call("status.py")
