#!/usr/bin/env python3
"""Remember idea runs across projects and chats: ~/.local/share/idea/ holds one line per run.

usage: log.py RUN --top "idea A; idea B; idea C" [--topic "..."]    the run is finished: add or update its line, keep the results per writer,
                                                                    and close RUN/costs.jsonl with the time and the meter, for estimate.py
       log.py RUN --kept "idea A" --why "..."                       the user chose this one
       log.py RUN --dropped "idea B" --why "..."                    the user does not want this one
       log.py --list                                                show the index
"""
import argparse, json, sys
from datetime import date, datetime
from pathlib import Path

sys.dont_write_bytecode = True
from estimate import usage
from funnel import HOME, costs, kind_of

INDEX, CHOICES, WRITERS = HOME / "runs.jsonl", HOME / "choices.jsonl", HOME / "writers.jsonl"
rows = lambda f: [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
keep = lambda f, some: f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in some))


def listing():
    lines = ["# Idea runs, newest first", ""]
    for r in sorted(reversed(rows(INDEX)), key=lambda r: r["date"], reverse=True):  # of one day, the last one logged comes first
        lines.append(f"- {r['date']}, {r['mode']}: **{r['topic']}**. Top: {r['top'].rstrip('.')}{'' if r['top'].endswith(('?', '!')) else '.'} "
                     + "".join(f"{what}: {'; '.join(r[what])}. " for what in ("kept", "dropped") if r.get(what)) + f"`{r['run']}`")
    return "\n".join(lines if rows(INDEX) else [*lines, "No run is logged yet."])


ap = argparse.ArgumentParser()
ap.add_argument("run", nargs="?")
for name in ("topic", "top", "kept", "dropped", "why"):
    ap.add_argument("--" + name, default="")
ap.add_argument("--list", action="store_true")
a = ap.parse_args()
if a.list or not a.run:
    print(listing())
    raise SystemExit
run = Path(a.run).resolve()
if not run.is_dir():
    raise SystemExit(f"{run} is not a run folder")
HOME.mkdir(parents=True, exist_ok=True)
info = json.loads((run / "run.json").read_text()) if (run / "run.json").exists() else {}
kind = kind_of(info) if info.get("mode") else "normal"
if info.get("want", 1) > 1:
    kind = f"{info['want']} ideas" + ("" if kind == "standard" else f", {kind} run")
kind = kind.replace("test-", "test, ")
index = rows(INDEX)
line = next((r for r in index if r["run"] == str(run)), None)
if line is None:
    line = {"date": info.get("created", str(date.today())), "mode": kind, "topic": a.topic or info.get("topic") or run.name, "top": "", "run": str(run)}
    index.append(line)
line.update({k: v for k, v in (("topic", a.topic), ("top", a.top)) if v})
for what, other in (("kept", "dropped"), ("dropped", "kept")):
    idea = getattr(a, what)
    if idea:  # the latest word counts
        line[what] = [x for x in line.get(what, []) if x != idea] + [idea]
        line[other] = [x for x in line.get(other, []) if x != idea]
        keep(CHOICES, [r for r in rows(CHOICES) if (r["run"], r["idea"]) != (str(run), idea)]
             + [{"date": str(date.today()), "topic": line["topic"], "idea": idea, "choice": what, "why": a.why, "run": str(run)}])
keep(INDEX, index)
if a.top and info.get("started") and not any(c["step"] == "whole run" for c in costs(run)):
    with (run / "costs.jsonl").open("a") as f:
        f.write(json.dumps({"step": "whole run", "start": info["started"], "end": datetime.now().astimezone().isoformat(timespec="seconds"), "week_after": usage()}) + "\n")
tally = run / "key/by-writer.json"
if tally.exists():
    keep(WRITERS, [r for r in rows(WRITERS) if r["run"] != str(run)]
         + [{"date": line["date"], "topic": line["topic"], "effort": info.get("effort"), "writers": json.loads(tally.read_text()), "run": str(run)}])
(HOME / "INDEX.md").write_text(listing() + "\n")
print(f"logged in {HOME / 'INDEX.md'}")
