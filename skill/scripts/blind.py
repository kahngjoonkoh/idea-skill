#!/usr/bin/env python3
"""Write the surviving ideas in one shared format, unlabelled and shuffled.

usage: blind.py RUN            after the first check:  RUN/checks.json -> RUN/blind/P01.md ... for the second checkers
       blind.py RUN --final    after the second check: + RUN/second.json -> RUN/final/P01.md ... for the scorers

The key goes to RUN/blind-key.json; an idea keeps its P number for good. Readers get the idea, the closest papers,
which searches were run, which scripts produced its numbers and, in the final version, what the short test did. The
checkers' verdicts and opinions stay behind.
"""
import hashlib, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
from funnel import state

run, last = Path(sys.argv[1]).resolve(), "--final" in sys.argv[2:]
load = lambda n, other=None: json.loads((run / n).read_text()) if other is None or (run / n).exists() else other
FIELDS = {"example": "Example", "question": "Question", "why_unknown": "Why the answer is not known",
          "hypothesis": "What we expect, and why", "rivals": "Rival explanation", "predictions": "What each would predict",
          "design": "Design", "analysis_plan": "Deciding comparison", "outcomes": "What each outcome would mean",
          "smallest_version": "Smallest version worth publishing", "pilot": "First cheap test", "cost": "Cost and hardware",
          "others_can_reuse": "What others can use afterwards"}
mode = load("run.json").get("mode")
own, funnel = mode == "test", state(run) if mode == "standard" else None  # in a standard run only the best go on, see funnel.py
drafts = [d["id"] for d in load("drafts.json")]
verdicts = {v["id"]: v for g in load("checks.json") for v in (g.get("verdicts") or [])}
key = load("blind-key.json", {})
given = load("blind-numbers.json", {}) or dict(key)  # every number ever given out, so that none is used twice
second = {c["id"]: c for c in load("second.json", {"checks": []})["checks"]}
swapped = []


def plain(text: str, p: str) -> str:
    """Take out ids of this run, and only those: P53 and P95 mean something else."""
    ids = re.compile(r"(?<![\w/.:-])(?:" + "|".join(sorted({*drafts, *given})) + r")(?![\w-])")
    swapped.extend(f"{p}: ...{text[max(0, m.start() - 40):m.end() + 40]}...".replace("\n", " ") for m in ids.finditer(text))
    text = ids.sub("another idea", text)
    return re.sub(r"\b([Tt])(he|his) (?:original draft|draft(?='s\b|[.,;:)]|\s+(?:is|was|had|has|says|said|claims|claimed|assumes|assumed|predicts|predicted|expects|expected|proposes|proposed)\b))", r"\1his idea", text)


def write(folder: str, p: str, v: dict, c: dict | None) -> bool:
    """One idea as text. `c` holds the second check, whose amended parts replace the first checker's. True if the file changed."""
    amended = {a["part"]: a["text"].strip() for a in (c or {}).get("amended", [])}
    f = {**v["final"], **amended}
    as_told = own and v["verdict"] in ("REFUTED", "MERGED")  # then `final` only holds reasons, and the owner's own words go on
    if as_told:
        title = "The idea, in its owner's words"
        body = (run / "drafts" / f"{v['id']}.md").read_text().strip()
        body += "".join(f"\n\n## {FIELDS.get(k, 'Title')}, as it should now read\n{t}" for k, t in amended.items())
    else:
        title, body = f["title"], "\n\n".join(f"## {name}\n{f[k].strip()}" for k, name in FIELDS.items() if f.get(k, "").strip())
    near = "\n".join(f"- {w['work']} (read: {w['read']}). {w['what_it_does']}" + ("" if as_told else f" Leaves open: {w['leaves_open']}") for w in v["closest"])
    near += "".join(f"\n- {w['work']} (read: {w['read']}). {w['what_it_does']}" for w in (c or {}).get("new_neighbours", []))
    text = f"# {p}: " + plain(f"{title}\n\n{body}\n\n## Closest published work found\n{near}\n\n## Searches run\n{v['searches']}\n", p)
    if c:
        text = text.rstrip() + "\n" + plain(c["searches"], p) + "\n"
    if v.get("simulations", "").strip():  # kept as written, because it holds file paths
        text += f"\n## Small simulations behind the numbers\n{v['simulations'].strip()}\n"
    if c:
        t = c["test"]
        text += "\n## Short test already run\n" + plain(f"{t['what']}\nSettings: {t['settings']}\nWhat would count against the idea, written down before: {t['against_if']}\nResult: {t['result']}\n", p)
    out = run / folder / f"{p}.md"
    out.parent.mkdir(exist_ok=True)
    before = out.read_text() if out.exists() else None
    out.write_text(text)
    return before != text


if not last:
    missed = [d for d in drafts if d not in verdicts]
    keep = [v for v in verdicts.values() if (v["id"] in {*funnel["stands"], *funnel["next"]} if funnel else own or v["verdict"] in ("SURVIVES", "NARROWED"))]
    keep.sort(key=lambda v: hashlib.sha256((run.name + v["id"]).encode()).hexdigest())  # a fixed shuffle
    free = (f"P{n:02d}" for n in range(1, 1000) if f"P{n:02d}" not in given)
    given |= {next(free): v["id"] for v in keep if v["id"] not in given.values()}
    key = {p: d for p, d in given.items() if d in {v["id"] for v in keep}}
    changed = [p for p, d in key.items() if write("blind", p, verdicts[d], None)]
    (run / "blind-numbers.json").write_text(json.dumps(given, indent=1))
    (run / "blind-key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(key)} ideas for the second check: {json.dumps(list(key))}")
    for v in verdicts.values():
        if v not in keep:
            why = v["answered_by"] or v["weakest_point"] if v["verdict"] == "REFUTED" else "ranked lower; it goes on only if too many others fall" if funnel and v["verdict"] != "MERGED" else ""
            print(f"left out: {v['id']} {v['verdict']} {v.get('merged_into') or ''} - {v['in_one_sentence']}" + (f" ({why})" if why else ""))
    stale = [p for p in changed if p in second]
    if stale:
        print(f"CHANGED SINCE THEIR SECOND CHECK: {json.dumps(stale)}. Run second.js again with these ids and save as second again.")
    if missed and not funnel:
        print(f"NEVER CHECKED (the checker failed): {' '.join(missed)}. Run check.js again with only these, save as checks again, then run this script again.")
    elif not key:
        print("Nothing survived, so there is nothing to check again or to score. Go on to table.py and the report.")
else:
    lacking = [p for p in key if p not in second]
    ready = [p for p in key if p in second and second[p]["stands"] != "falls"]
    for p in ready:
        write("final", p, verdicts[key[p]], second[p])
    for f in (run / "final").glob("P*.md"):  # an idea that fell after all must not be scored
        if f.stem not in ready:
            f.unlink()
    print(f"{len(ready)} ideas to score: {json.dumps(ready)}")
    for p in key:
        if p in second:
            c = second[p]
            print(f"{p} = {key[p]} {c['stands'].upper()}; prior work: {c['novelty_verdict']}; short test: {c['test']['reading']}. {c['bottom_line']}"
                  + (f"\n    falls because: {c['falls_because']}" if c["stands"] == "falls" else ""))
    if lacking and not funnel:
        print(f"NO SECOND CHECK: {json.dumps(lacking)}. Run second.js with only these ids, save as second again, then run this script again.")
    elif not ready:
        print("Nothing is left to score." if funnel else "Nothing is left to score. Go on to " + ("the report." if own else "table.py and the report."))
if swapped:
    print("Ids of this run were replaced by 'another idea' here; if one was something else, reword it in checks.json or second.json and run this again:")
    print("\n".join("  " + s for s in dict.fromkeys(swapped)))
