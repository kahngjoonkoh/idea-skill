#!/usr/bin/env python3
"""Gather the drafts of every writer, give them ids, and say which to check.

usage: collect.py RUN                  a standard run: save.py calls this after quick.js. It fills RUN/drafts, checks.json and the briefs
                                       a deeper run: once every writer is done -> RUN/drafts/D01.md ... and RUN/drafts.json, shuffled
       collect.py RUN --go             the same with what is there, when a writer had to be stopped
       collect.py RUN --mine FILE ...  the user's own ideas, one file each, instead of writers

Ids are given once and never change. Who wrote which draft, and IDEAgent's own marks, go to RUN/key/. Checkers and
scorers must not read that folder, and you should not either before the scores are in: a hint or an order that
follows the writer would spoil the comparison.
"""
import hashlib, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
from funnel import name, read


def from_ideagent(run: Path):
    files = sorted((run / "gen/tool-output").glob("candidates_*.jsonl"))
    rows = [json.loads(l) for l in files[0].read_text().splitlines() if l.strip()] if files else []
    rows = [r for r in rows if "PLACEHOLDER" not in json.dumps([r["signature"], r["rubric_assessment"], r["soundness_rationales"]])]  # still being judged
    name = {r["id"]: f"IDEAgent draft {n}" for n, r in enumerate(rows, 1)}
    # One version per line of descent goes on: the newest that is neither fatally flawed nor a duplicate.
    # "replaced" marks a draft that repeats an earlier one, beats it and takes its place.
    twin = lambda r: r["duplicate_ids"] and r["outcome"] != "replaced"
    pick = {r["lineage_id"]: r["id"] for r in rows if not r["soundness_fatal"] and not twin(r)}
    for r in rows:
        skip = ("judges found it fatally unsound" if r["soundness_fatal"]
                else f"duplicate of {', '.join(name.get(i, i) for i in r['duplicate_ids'])}" if twin(r)
                else f"replaced by {name[pick[r['lineage_id']]]}" if pick[r["lineage_id"]] != r["id"] else "")
        yield {"writer": "ideagent", "source": name[r["id"]], "text": r["idea_text"], "skip": skip, "about": r["signature"].get("problem", ""),
               "marks": {"tool_id": r["id"], "outcome": r["outcome"], "non_obviousness": r["non_obviousness"], "clarity": r["mechanism_clarity"],
                         "soundness": round(r["soundness_100"]), "feasibility": r["feasibility"], "distinct": r["diversity_score"]}}


def from_others(run: Path):
    f = run / "fresh.json"
    d = json.loads(f.read_text()) if f.exists() else {}
    for r in d.get("full", []):
        yield {"writer": "fresh", "source": f"card {r['card']}", "text": r["text"], "skip": "", "about": r["title"], "marks": {"area": r.get("area", "")}}
    for n, r in enumerate(d.get("plain", []), 1):
        yield {"writer": "plain", "source": f"plain {n}", "text": r["text"], "skip": "", "about": r["title"], "marks": {}}


def unfinished(run: Path, split: dict) -> list[str]:
    log, out = run / "gen/steps.log", []
    last = json.loads(log.read_text().splitlines()[-1]) if log.exists() and log.read_text().strip() else {}
    if split.get("ideagent") and last.get("status") != "COMPLETE":
        out.append(f"IDEAgent ({max(0, last.get('drafts', 0))} of {split['ideagent']} written)")
    if split.get("fresh", 0) + split.get("plain", 0) and not (run / "fresh.json").exists():
        out.append("the fresh and plain writers (or fresh.json is not saved yet)")
    elif (run / "fresh.json").exists():
        d = json.loads((run / "fresh.json").read_text())
        out += [f"{who} writers ({len(d.get(part, []))} of {split[who]})" for who, part in (("fresh", "full"), ("plain", "plain")) if len(d.get(part, [])) < split.get(who, 0)]
    return out


def from_quick(run: Path, info: dict):
    """A standard run: quick.js has written and checked the drafts. Its result becomes the files that the later steps read. Can be repeated."""
    rounds = read(run / "quick.json", {"rounds": []})["rounds"]
    if not rounds:
        sys.exit("no drafts yet")
    cards, lines = [c for r in rounds for c in r["cards"]], lambda some: "\n".join(f"- {x}" for x in some) or "- (none found)"
    for folder in ("drafts", "key"):
        (run / folder).mkdir(exist_ok=True)
    for c in cards:
        parts = (c["central_idea"], f"Why it matters: {c['why_it_matters']}", f"Why it is not obvious: {c['why_not_obvious']}", f"Prediction: {c['key_prediction']}")
        (run / "drafts" / f"{name(c['card'])}.md").write_text(f"# {c['title']}\n\n" + "\n\n".join(parts) + "\n")
    write = lambda n, what: (run / n).write_text(json.dumps(what, indent=1, ensure_ascii=False))
    write("drafts.json", [{"id": name(c["card"]), "words": len((run / "drafts" / f"{name(c['card'])}.md").read_text().split())} for c in cards])
    write("key/writers.json", [{"id": name(c["card"]), "writer": c["writer"], "source": f"draft {c['card']}", "about": c["title"], "skip": "", "marks": {"area": c["area"], "direction": c["direction"]}} for c in cards])
    checks = []
    for r in rounds:
        same = {x["card"]: name(x["same_as"]) for x in r["repeats"]}
        checks.append({"key": f"quick check from draft {r['start'] + 1} on", "ids": [name(c["card"]) for c in r["cards"]],
                       "verdicts": [{**v, "id": name(v["card"]), "verdict": "MERGED" if v["card"] in same else v["verdict"], "merged_into": same.get(v["card"], "")} for v in r["results"]]})
    write("checks.json", checks)
    # What a top-up round starts from, and what its writers' helpers have to stay away from
    first, own = rounds[0], run / "on-the-table.md"
    papers = [f"[{p['id']}] {p['title']} ({p['year']}). {p['found']} Leaves open: {p['leaves_open']}" for p in first["papers"]]
    (run / "field.md").write_text(f"# What a quick search of the field found\n\n## Papers\n{lines(papers)}\n\n## Settled\n{lines(first['settled'])}\n\n## Disputed or surprising\n{lines(first['disputed'])}\n")
    (run / "taken.md").write_text("# Ideas that exist already\n\n" + (own.read_text().strip() + "\n" if own.exists() else "") + lines(f"{c['title']} {c['central_idea']}" for c in cards) + "\n")
    if not (run / "judge-brief.md").exists():
        blanks = iter([f"One person wants research ideas on this topic: {info['topic'].strip().rstrip('.')}.", "the topic itself; they named no others",
                       "The question is about the topic itself.", "The topic is only an example, a tool or a data source.",
                       "The answer matters beyond one setting or one toy case.", "It is true of one system at one setting, and nothing says why it should carry further.",
                       "It can be settled with the resources in section 4.", "It needs people, data or machines that nobody has offered.",
                       f"Settled:\n{lines(first['settled'])}\n\nDisputed or surprising:\n{lines(first['disputed'])}",
                       info.get("have") or "Not stated. Assume one person with an ordinary computer and public data, and say what more an idea would need."])
        text = re.sub(r"<!--.*?-->\n?", "", Path(__file__).with_name("template-judge-brief.md").read_text(), flags=re.S)
        (run / "judge-brief.md").write_text(re.sub(r"<<.*?>>", lambda m: next(blanks), text, flags=re.S))
    counts = {k: sum(v["verdict"] == k for c in checks for v in c["verdicts"]) for k in ("SURVIVES", "NARROWED", "REFUTED", "MERGED")}
    lost = [name(c) for r in rounds for c in r["unchecked"]]
    print(f"{len(cards)} drafts: {counts['SURVIVES']} stand as written, {counts['NARROWED']} narrowed, {counts['REFUTED']} refuted, {counts['MERGED']} repeat a better one"
          + (f". Never checked, because the helper gave no answer: {', '.join(lost)}" if lost else ""))


def main():
    run, rest = Path(sys.argv[1]).resolve(), sys.argv[2:]
    info = read(run / "run.json", {})
    if info.get("mode") == "standard":
        return from_quick(run, info)
    index, key = run / "drafts.json", run / "key/writers.json"
    if rest[:1] == ["--mine"] and index.exists():  # the wording may still change until somebody has checked it
        stored = [run / "drafts" / f"{d['id']}.md" for d in json.loads(index.read_text())]
        if [f.read_text().strip() for f in stored] != [Path(f).read_text().strip() for f in rest[1:]]:
            if (run / "checks.json").exists():
                sys.exit("These ideas differ from the ones that were already checked. Start a new test run for the new wording.")
            index.unlink()
            for f in stored:
                f.unlink()
    if not index.exists():
        if rest[:1] == ["--mine"]:
            rows = [{"writer": "user", "source": f, "text": Path(f).read_text(), "skip": "", "about": "", "marks": {}} for f in rest[1:]]
        else:
            waiting = unfinished(run, json.loads((run / "run.json").read_text()).get("split", {"ideagent": 1}))
            if waiting and rest != ["--go"]:
                sys.exit("not finished yet: " + "; ".join(waiting) + "\nNo ids given. Add --go to carry on with what is there.")
            rows = [*from_ideagent(run), *from_others(run)]
            rows.sort(key=lambda r: hashlib.sha256((run.name + r["writer"] + r["source"]).encode()).hexdigest())
        if not rows:
            sys.exit("no drafts yet")
        (run / "drafts").mkdir(exist_ok=True)
        key.parent.mkdir(exist_ok=True)
        good, bad = [r for r in rows if not r["skip"]], [r for r in rows if r["skip"]]
        for kind, some in (("D", good), ("X", bad)):
            for n, r in enumerate(some, 1):
                r["id"] = f"{kind}{n:02d}"
        for r in good:
            (run / "drafts" / f"{r['id']}.md").write_text(r["text"].strip() + "\n")
        key.write_text(json.dumps([{k: r[k] for k in ("id", "writer", "source", "about", "skip", "marks")} | ({"text": r["text"]} if r["skip"] else {})
                                   for r in good + bad], indent=1, ensure_ascii=False))
        index.write_text(json.dumps([{"id": r["id"], "words": len(r["text"].split())} for r in good], indent=1))
        if bad:
            print(f"{len(bad)} left out by the writer's own judges; table.py lists them at the end")
    for d in json.loads(index.read_text()):
        text = " ".join((run / "drafts" / f"{d['id']}.md").read_text().split())
        print(f"{d['id']} ({d['words']} words) {text[:230]}")


if __name__ == "__main__":
    main()
