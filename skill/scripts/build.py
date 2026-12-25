#!/usr/bin/env python3
"""Turn RUN/brief.md and RUN/papers.json into the input of every writer.

usage: build.py RUN --name "Topic name" [--domain cs.AI]

IDEAgent's settings are its own, except: accepted drafts are not refined (that made ideas longer and less
feasible), three soundness votes instead of five with two enough to reject, and the brief goes in as paper 1
because IDEAgent never shows a model the topic name. It still gives a draft that narrowly misses a gate one
repair (auxiliary_attempt_limit: 0 would switch that off). The other writers get RUN/fresh/packet-NN.md: the
brief and the same abstracts, in a different order for each. Run this again after changing the brief or the
papers, as long as nothing has been written.
"""
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path

CONFIG = """# IDEAgent settings: {drafts} drafts, accepted drafts are not refined.
data:
  input_jsonl: {gen}/topic.jsonl
  output_dir: {gen}/tool-output
run:
  init_topic_idx: 0
  end_topic_idx: 1
  resume: true
  max_budget: {drafts}
  forced_exploration_steps: {drafts}
  soundness_n: 3
  soundness_floor: 60
  soundness_fatal_threshold: 3
  soundness_fatal_min_votes: 2
  nb_min: 60
  clarity_min: 60
  feasibility_actionable_min: 60
  diversity_D: 60
  repair_margin: 20
  repair_diversity_D: 45
  accepted_capacity: {capacity}
  accepted_refinement_limit: 0
  novelty_branch_limit: 0
  repair_capacity: 1
  repair_attempt_limit: 1
  auxiliary_attempt_limit: 2
  press_nb_target: 90
  press_soundness_target: 80
  press_clarity_target: 80
  press_feasibility_target: 0
  rejected_pending_cap: 20
  consolidate_every: 12
  signature_char_cap: 256
  history_field_char_cap: 120
  relative_nb_max_retries: 2
  early_nb_weight: 0.7
  early_soundness_weight: 0.2
  early_clarity_weight: 0.1
  late_nb_weight: 0.4
  late_soundness_weight: 0.4
  late_clarity_weight: 0.2
  repair_priority_novelty_weight: 0.5
  repair_priority_closeness_weight: 0.35
  repair_priority_remaining_weight: 0.15
  repair_closeness_soundness_weight: 0.55
  repair_closeness_nb_weight: 0.15
  repair_closeness_clarity_weight: 0.3
  refinement_priority_novelty_weight: 0.6
  refinement_priority_headroom_weight: 0.25
  refinement_priority_remaining_weight: 0.15
  refinement_headroom_soundness_weight: 0.65
  refinement_headroom_clarity_weight: 0.35
  seed: 0
client:
  request_timeout: 3600
agents:
"""
ROLE = """  {role}:
    model_id: claude-code-session-subagent
    api_key_env: UNUSED_NO_NETWORK_CALLS
    enable_thinking: false
    max_new_tokens: 12288
    port: 8081
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--drafts", type=int, help="IDEAgent's share; normally left to run.json")
    ap.add_argument("--domain", default="cs.AI")
    a = ap.parse_args()
    run = a.run.resolve()
    info = json.loads((run / "run.json").read_text())
    split = info.get("split") or {}
    a.drafts = a.drafts or split.get("ideagent") or 10
    brief = re.sub(r"\s+", " ", re.sub(r"<!--.*?-->", "", (run / "brief.md").read_text(), flags=re.S)).strip()
    judge = re.sub(r"<!--.*?-->", "", (run / "judge-brief.md").read_text(), flags=re.S)
    for name, text in (("brief.md", brief), ("judge-brief.md", judge)):
        left = re.findall(r"<<.*?>>", text, flags=re.S)
        if left:
            sys.exit(f"{name} still has blanks to fill: {left[:3]}")
    papers = [{k: p[k] for k in ("title", "abstract")} | {"paper_id": p["id"]} for p in json.loads((run / "papers.json").read_text())]
    gen = run / "gen"
    if any(gen.glob("calls/*.answer.txt")) or (run / "fresh.json").exists():
        sys.exit(f"{run} already holds drafts. Changing the input now would orphan them; start a new run instead.")
    if gen.exists():  # only unanswered prompts from an earlier look at the input
        shutil.rmtree(gen)
    gen.mkdir()
    first = {"paper_id": "project-brief", "title": "Project brief: what the ideas are for", "abstract": brief, "full_text": brief}
    # target_papers is only checked for being non-empty; IDEAgent never puts it in a prompt.
    (run / "run.json").write_text(json.dumps({**info, "topic": a.name, "drafts": a.drafts}, indent=1))
    topic = {"domain_id": a.domain, "topic_id": info["slug"], "topic_name": a.name,
             "background_papers": [first] + papers, "target_papers": [papers[0]]}
    (gen / "topic.jsonl").write_text(json.dumps(topic, ensure_ascii=False) + "\n")
    (gen / "config.yaml").write_text(CONFIG.format(drafts=a.drafts, capacity=max(10, a.drafts), gen=gen)
                                     + "".join(ROLE.format(role=r) for r in ("ideator", "critic", "quality", "steno", "judge")))
    shutil.rmtree(run / "fresh", ignore_errors=True)
    (run / "fresh").mkdir()
    packets = 2 * split.get("fresh", 0) + split.get("plain", 0)
    for n in range(1, packets + 1):
        mixed = sorted(papers, key=lambda p: hashlib.sha256(f"{n}{p['paper_id']}".encode()).hexdigest())
        (run / "fresh" / f"packet-{n:02d}.md").write_text(f"# The goal\n\n{brief}\n\n# Abstracts of published papers, in no particular order\n\n"
                                                         + "\n\n".join(f"## [{p['paper_id']}] {p['title']}\n{p['abstract']}" for p in mixed) + "\n")
    words = len(brief.split()) + sum(len(p["abstract"].split()) for p in papers)
    print(f"IDEAgent writes {a.drafts}, fresh writers {split.get('fresh', 0)}, a plain prompt {split.get('plain', 0)}; brief of {len(brief.split())} words, {len(papers)} papers, about {words} words of background")
    if not 15 <= len(papers) <= 35:
        print("note: earlier runs used 27 papers")


if __name__ == "__main__":
    main()
