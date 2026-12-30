#!/usr/bin/env python3
"""Say which steps of a run are done, what comes next and how long the rest takes, from the files on disk.

usage: status.py [RUN] [--bulk MODEL|none]

Without RUN: every unfinished run in ./runs and ./idea-runs, and the newest one in detail. Works for run folders made
before version 1.0 too. It changes nothing, except with --bulk, which replaces the model the run was started with, for
example after the user changed model. Outside Claude Code it also writes the next call to RUN/call.json, for workflow.mjs.
"""
import argparse, json, os, re, shlex, sys, time
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
import estimate
from estimate import own, rounds, scoring, second as second_check, step, up
from funnel import costs, kind_of, looks, name, read, rules, state
from harness import harness

HERE = Path(__file__).resolve().parent
quoted = lambda f: shlex.quote(str(f))  # a folder's name may hold a space, and the commands printed here are run as they are
ap = argparse.ArgumentParser()
ap.add_argument("run", nargs="?")
ap.add_argument("--bulk", default="")
a = ap.parse_args()

if a.run:
    run = Path(a.run).resolve()
else:
    found = [f.parent.resolve() for b in ("runs", "idea-runs") for f in Path(b).glob("*/run.json") if read(f, {}).get("mode") and not (f.parent / "RESULTS.md").exists()]
    if not found:
        sys.exit("no unfinished run in ./runs or ./idea-runs; log.py --list shows the finished ones")
    found.sort(key=lambda r: r.stat().st_mtime, reverse=True)
    if len(found) > 1:
        print(f"{len(found)} unfinished runs here, newest first:")
        for r in found:
            i = read(r / "run.json", {})
            print(f"  {r}  {kind_of(i)}, started {i.get('created')}, topic: {i.get('topic') or 'not recorded'}")
        print()
    run = found[0]
if not run.is_dir():
    sys.exit(f"{run} is not a folder. Without one, status.py finds the unfinished runs here; log.py --list shows the finished ones.")
info = read(run / "run.json", {})
if not info.get("mode"):
    sys.exit(f"{run} is not a run this skill can continue. " + ("It is finished: read its RESULTS.md." if (run / "RESULTS.md").exists() else "It was made before runs could be continued."))
if harness() != info.get("harness", "claude") and harness():  # it goes on in another agent program than it was started in
    print(f"This run was started in {info.get('harness') or 'Claude Code'} and goes on with {harness()} helpers.")
claude, runner = harness() == "claude", f"node {quoted(HERE / 'workflow.mjs')}"
mode, common, split, old = info["mode"], info["common"], info.get("split", {}), "checks" not in info
if a.bulk:
    common["bulk"] = a.bulk
    if a.bulk == "none":
        common.pop("bulk")
    (run / "run.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
if old:  # made before version 1.0: its own kit does not limit what the helpers' scripts take
    common = {**common, "rules": f"{common.get('rules') or rules()}. Start every script of your own with \"bash {quoted(HERE / 'limited.sh')}\" in front of its command: it stops the script at 4 GB of memory or 10 minutes. "
              "If a test does not fit into that, make it smaller or say that it could not be done"}

has = lambda n: (run / n).exists()
filled = lambda n: has(n) and "<<" not in re.sub(r"<!--.*?-->", "", (run / n).read_text(), flags=re.S)
log = run / "gen/steps.log"
last = json.loads(log.read_text().splitlines()[-1]) if log.exists() and log.read_text().strip() else {}
drafts = {d["id"] for d in read(run / "drafts.json", [])}
verdict = {v["id"]: v["verdict"] for g in read(run / "checks.json", []) for v in (g.get("verdicts") or [])}
key = read(run / "blind-key.json", {})
second = {c["id"]: c["stands"] for c in read(run / "second.json", {"checks": []})["checks"]}
scored = {t["id"] for t in read(run / "scores.json", {"table": []})["table"] if t["totals"]}
standing = [p for p in key if second.get(p, "falls") != "falls"]
copied = lambda some, folder: all(has(f"{folder}/{p}.md") for p in some)


def standard_run() -> tuple[list, str, str]:
    """The steps of a standard or a smaller run, and for the first one that is open the exact call and what to do with its result"""
    s, want, kit = state(run), info["want"], run / "kit"
    quick = read(run / "quick.json", {"rounds": []})["rounds"]
    number = {d: p for p, d in read(run / "blind-numbers.json", {}).items()}
    about = {"topic": info["topic"], **({"have": info["have"]} if info.get("have") else {})}
    steps, calls = [], [("", "")]

    def workflow(file: str, save: str, **more):
        what = json.dumps({"scriptPath": str(kit / file), "args": {**common, **more}}, ensure_ascii=False)
        calls.append((f"Workflow({what})" if claude else what, f"python3 {quoted(kit / 'save.py')} {quoted(run)} {save} OUTPUT_FILE"))

    def again(after: str):  # save.py was cut off before it had finished
        steps.append((f"the bookkeeping after {after}", False, []))
        calls.append((f"python3 {quoted(kit / 'save.py')} {quoted(run)} {after}", ""))

    steps.append((f"look around, write {info['ideas']} drafts, check each once", bool(quick), rounds(info["ideas"])))
    if not quick:
        workflow("quick.js", "quick", **about, **split, looks=looks(info["ideas"]), start=0, **({"avoid": "on-the-table.md"} if has("on-the-table.md") else {}))
    elif {name(c["card"]) for r in quick for c in r["cards"]} != drafts or not has("judge-brief.md"):
        again("quick")
    if s["top_up"]:
        steps.append((f"top-up round: {s['top_up']} more drafts, because fewer than {want} are left", False, rounds(s["top_up"], look=False)))
        workflow("quick.js", "quick", **about, fresh=s["top_up"], plain=0, start=info["ideas"], avoid="taken.md", topUp=True)
    elif len(quick) > 1:
        steps.append(("top-up round", True, []))
    if info["checks"] > 1:
        sure = bool(quick) and not s["top_up"]  # only then is it known who goes on
        on, ready = [number.get(d) for d in s["next"]], [number[d] for d in s["standing"] if d in number]
        if sure and not (all(on) and copied(on, "blind")):
            again("quick")
        many = len(on) if sure else min(want + 2, info["ideas"])
        checked = sure and not on
        steps.append(("second check and short test" + (f" ({len(s['stands'])} of {len(s['stands']) + many})" if sure else ""), checked, [second_check(many)] if many else []))
        if sure and on:
            workflow("second.js", "second", ids=on, short=True)
        if checked and not copied(ready, "final"):
            again("second")
        rated = checked and set(ready) <= scored
        steps.append(("scores", rated, [scoring(len(ready) if checked else want + 2, info["effort"])]))
        if checked and not rated:
            workflow("score.js", "scores", ids=ready)
        if rated and not (has("ranking.json") and {r["blind_id"] for r in read(run / "ranking.json", [])} == set(ready)):
            again("scores")
    steps.append(("report", has("RESULTS.md"), []))
    return steps, *(calls[1] if len(calls) > 1 else calls[0])


# Every step: its name, whether it is done, and what it still takes (see estimate.py)
call = then = ""
if mode == "standard":
    STEPS, call, then = standard_run()
elif mode == "quick":  # before version 1.0
    STEPS = [("topic and directions in quick-input.json", has("quick-input.json") or has("quick.json"), []), ("quick.js", has("quick.json"), rounds(info["ideas"])), ("report", has("RESULTS.md"), [])]
else:
    got = bool(drafts)  # once the ids are given out, writers that did not finish no longer matter
    one = got and drafts <= set(verdict)
    goes_on = {d for d in drafts if mode == "test" or verdict.get(d) in ("SURVIVES", "NARROWED")}
    numbered = one and has("blind-key.json") and goes_on == set(key.values())
    two = numbered and set(key) <= set(second)
    final = two and copied(standing, "final")
    unchecked, survive = len(drafts - set(verdict)) if got else info["ideas"] or 1, len(goes_on) if one else round(0.7 * (len(drafts) or info["ideas"])) or 1
    unsure = [second_check(len(set(key) - set(second)) if numbered else survive)]
    if mode == "test":
        STEPS = [("judge brief", bool(verdict) or filled("judge-brief.md"), []), ("collect the user's idea", got, []), ("first check", one, [step("first check")]), ("blind copy", numbered, [])]
        if info.get("checks", 2) > 1:
            STEPS += [("second check", two, unsure), ("final copy", final, [])]
        STEPS.append(("report", has("RESULTS.md"), []))
    else:
        written = max(0, last.get("drafts", 0))
        wrote = got or last.get("status") == "COMPLETE"
        STEPS = [("brief", got or filled("brief.md"), []), ("scan", got or has("scan.json"), [step("scan", 8)]), ("choose papers", got or has("papers.json"), []), ("judge brief", got or filled("judge-brief.md"), []),
                 ("build", got or has("gen/config.yaml"), []), (f"IDEAgent's drafts ({written} of {split.get('ideagent')})", wrote, [step("IDEAgent draft", max(1, split.get("ideagent", 5) - written), in_a_row=True)]),
                 ("fresh and plain drafts", got or has("fresh.json"), [step("fresh writers", size=split.get("fresh", 5) / 5, beside=not wrote)]), ("collect", got, []),
                 (f"first check ({len(drafts & set(verdict))} of {len(drafts) or info['ideas']})", one, [step("first check", up(unchecked, 2))]), ("blind copies", numbered, []),
                 (f"second check ({len(set(key) & set(second))} of {len(key) if numbered else 'the survivors'})", two, unsure), ("final copies", final, []),
                 ("scores", final and set(standing) <= scored, [scoring(len(standing) if final else survive, info["effort"])]), ("table", has("ranking.json"), []), ("report", has("RESULTS.md"), [])]

print(f"{run}\nkind: {kind_of(info)}{' (made before version 1.0)' if old else ''}, " + (f"{info['want']} ideas wanted, " if info.get("want", 1) > 1 else "") + f"topic: {info.get('topic') or 'not recorded'}")
guide = {"normal": "deeper", "deep": "deeper"}.get(mode, mode)
print(f"follow: {HERE.parent / 'references/older-runs.md'}" if old else f"follow: {run / 'kit' / (guide + '.md')}, and common.md next to it")
if mode != "standard":
    print(f"common args: {json.dumps(common)}" + ("" if claude else "\nworkflows: no Workflow tool here; see \"Outside Claude Code\" in common.md, with this command: " + runner))
if split.get("fresh") and mode != "standard":
    print(f"fresh.js also takes: keep {split['fresh']}, plain {split['plain']}")
for label, done, _ in STEPS:
    print(f"  {'done' if done else 'TO DO':<6} {label}")

# A workflow can finish after the copy that started it was gone. Its result is then only in Claude Code's own folder, or in RUN/work.
making = json.loads(call.removeprefix("Workflow(").removesuffix(")"))["scriptPath"] if call.startswith(("Workflow(", "{")) else ""
saved = {c.get("from") for c in costs(run)}
started = datetime.fromisoformat(info["started"]).timestamp() if info.get("started") else (run / "kit").stat().st_mtime if has("kit") else (run / "run.json").stat().st_ctime
for f in [*Path(os.environ.get("CLAUDE_CODE_TMPDIR") or "/tmp").glob("claude-*/*/*/tasks/*.output"), *run.glob("work/*/*.output")]:
    try:
        if f.name in saved or f.is_symlink() or f.stat().st_mtime < started:
            continue
        text = f.read_text()
        if text.startswith("{") and f"run folder: {run}" in (d := json.loads(text)).get("logs", []):
            print(f"FINISHED BUT NOT SAVED: {f} ({d.get('summary', '')[:70]}). Keep it with save.py instead of repeating that step.")
            if making and f"description: '{d.get('summary')}'" in Path(making).read_text():
                call, then, making = then.replace("OUTPUT_FILE", quoted(f)), "", ""  # it is the result that the next step would make again
    except (OSError, ValueError):
        continue

if making and not claude:  # no Workflow tool: the call goes into a file, so that nobody has to copy it
    (run / "call.json").write_text(call + "\n")
    call = f"{runner} start {quoted(run / 'call.json')}"
    then = f"wait for it with the command that this prints, then: {then}"
for f in run.glob("work/*/alive"):
    if time.time() - f.stat().st_mtime < 30 and not list(f.parent.glob("*.output")):
        print(f"STILL RUNNING: {f.parent.name}. Do not start it again; wait with: {runner} wait {quoted(f.parent)}")

todo = [(label, takes) for label, done, takes in STEPS if not done]
if todo:
    kind = {"normal": "deeper", "deep": "deeper", "quick": "smaller"}.get(kind_of(info), kind_of(info)).replace("test-smaller", "test").replace("test-deeper", "test")
    left = [t for _, takes in todo for t in takes] + [own(kind, info.get("want") or 5, part=len(todo) / len(STEPS))]
    try:
        ran = any(kind_of(i) == {"normal": "deeper", "deep": "deeper"}.get(mode, kind_of(info)) for i, _ in estimate.finished())
        print(f"left: {estimate.say(left, info['effort'], common.get('bulk', ''))}" + ("" if ran else " (estimate)"))
    except SystemExit as e:
        print(f"left: unknown, {e}")
print(f"next: {todo[0][0]}" if todo else "finished")
if todo and call:
    print(f"call: {call}" + (f"\nthen: {then}" if then else ""))
