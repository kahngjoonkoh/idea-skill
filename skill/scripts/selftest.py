#!/usr/bin/env python3
"""Checks the skill with pretend helpers. No model is called, no run is started, and nothing outside a temporary folder changes.

usage: selftest.py [WORD ...]     every part, or only the parts whose name contains a WORD: calls, question, whole, lost, short, smaller, test,
                                  deeper, older, harness, limits, text, fetch, install
       selftest.py --ask          also ask a model once which number is the count in a dozen requests; this uses a little of the plan

Needs Node.js, which the skill itself does not. Run it after every change to the skill. Whole runs are driven the way the copy of a chat does it:
by the calls that status.py prints. The part "deeper" is skipped if IDEAgent is not installed; the first deeper run installs it. The part "install"
needs a checkout, because an installed copy does not hold install.sh. All names, dates and figures in here are made up.
"""
import itertools, json, os, re, shlex, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parent.parent
CHECKOUT = SKILL.parent if SKILL.name == "skill" and (SKILL.parent / "install.sh").exists() else None  # the repository; None in an installed copy
TOP = Path(tempfile.mkdtemp(prefix="idea self-test "))  # with a space, because people's folders have them
BASE = TOP / "runs"
for folder in ("bin", "runs", "index", "config", "tmp"):
    (TOP / folder).mkdir()
(TOP / "bin/claude").write_text("""#!/bin/sh
printf '%s\\n' "$*" >> "$0.asked"
if [ "$1" = auth ]; then
  case "$FAKE_PLAN" in fail) exit 1 ;; *) printf '%s\\n' "$FAKE_PLAN" ;; esac
  exit 0
fi
case "$FAKE_USAGE" in
  fail) echo "not logged in" >&2; exit 1 ;;
  hang) exec sleep 30 ;;
  "") printf 'Current week (all models): 12%% used · day 2 of 7 · resets Jan 5, 4pm (UTC)\\nCurrent week (Fable): 5%% used · resets Jan 5, 4pm (UTC)\\n\\nLast 24h · 1000 requests\\n  50%%  A tip about the limits\\n' ;;
  *) printf '%s\\n' "$FAKE_USAGE" ;;
esac
""")
(TOP / "bin/claude").chmod(0o755)
ENV = {**os.environ, "PATH": f"{TOP / 'bin'}:{os.environ['PATH']}", "IDEA_INDEX": str(TOP / "index"), "CLAUDE_CONFIG_DIR": str(TOP / "config"), "CLAUDE_CODE_TMPDIR": str(TOP / "tmp"),
       "PYTHONDONTWRITEBYTECODE": "1", "IDEA_HARNESS": "claude", "IDEA_USAGE_TIMEOUT": "10", "FAKE_USAGE": "", "FAKE_PLAN": '{"subscriptionType": "ultra"}'}
IDEAGENT = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import new_run; print(new_run.IDEAGENT)", str(SKILL / "scripts")], capture_output=True, text=True).stdout.strip()  # where the user has it
os.environ |= {"IDEA_INDEX": ENV["IDEA_INDEX"], "IDEA_HARNESS": "claude"}  # for what is imported here: otherwise the user's own finished runs change the figures
bad, counter = [], itertools.count(1)


def ok(what, cond, more=""):
    print(("ok    " if cond else "FAIL  ") + what + ("" if cond else f"\n      {str(more)[:1500]}"))
    if not cond:
        bad.append(what)


def sh(script, *a, fail=False, env=None, cwd=TOP):
    p = subprocess.run([sys.executable, str(script), *map(str, a)], capture_output=True, text=True, env={**ENV, **(env or {})}, cwd=cwd)
    if (p.returncode != 0) != fail:
        ok(f"{Path(script).name} {' '.join(map(str, a))[:80]} ends as expected", False, f"exit {p.returncode}\n{p.stdout[-500:]}\n{p.stderr[-900:]}")
    return p.stdout + p.stderr


def new(slug, *a):
    return Path(json.loads(sh(SKILL / "scripts/new_run.py", slug, "--topic", f"topic of {slug}", "--base", BASE, *a))["run"])


def no_runs():
    """Forget the finished runs, because their pretend times would find their way into the next estimate"""
    shutil.rmtree(TOP / "index")
    (TOP / "index").mkdir()


def line(text, start):
    return next((l[len(start):] for l in reversed(text.splitlines()) if l.startswith(start)), "")


def status(run):
    return sh(SKILL / "scripts/status.py", run)


def play(script, args, scenario=""):
    """One workflow with pretend helpers -> its output file, and what the harness saw"""
    n = next(counter)
    (TOP / f"args{n}.json").write_text(json.dumps(args))
    p = subprocess.run(["node", str(SKILL / "scripts/selftest.mjs"), str(script), str(TOP / f"args{n}.json"), str(TOP / f"w{n}.output"), scenario], capture_output=True, text=True, env=ENV)
    seen = json.loads(p.stdout) if p.returncode == 0 else {"logs": [], "count": {}, "helpers": 0}
    wrong = [l for l in seen["logs"] if l.startswith("!!")]
    if p.returncode or wrong:
        ok(f"{Path(script).name} runs cleanly ({scenario or 'plain'})", False, "\n".join(wrong) or p.stderr[-900:])
    return TOP / f"w{n}.output", seen


def result(out):
    return json.loads(Path(out).read_text())["result"]


def drive(run, scenarios=(), steps=14):
    """Do what the copy does: make the printed call, save its result as told, go on until the report is next"""
    text, seen, scenarios = status(run), [], list(scenarios)
    for _ in range(steps):
        if line(text, "next: ") in ("report", "finished"):
            break
        call = line(text, "call: ")
        if not call.startswith("Workflow("):
            text = sh(*shlex.split(call)[1:])
            seen.append((Path(shlex.split(call)[1]).name, {}, {}))
            continue
        d = json.loads(call[9:-1])
        out, facts = play(d["scriptPath"], d["args"], scenarios.pop(0) if scenarios else "")
        seen.append((Path(d["scriptPath"]).name, d["args"], facts))
        failed = isinstance(result(out), dict) and result(out).get("ended")
        text = sh(*(out if w == "OUTPUT_FILE" else w for w in shlex.split(line(text, "then: "))[1:]), fail=bool(failed))
        if failed:
            text = status(run)
    return seen, text


def names(seen):
    return [s[0].removesuffix(".js") for s in seen]


def finish(run):
    (run / "RESULTS.md").write_text("done\n")
    sh(run / "kit/log.py", run, "--top", "A; B")
    ok("  and then it is finished", line(status(run), "next: ") == "" and "finished" in status(run))


def leaks(run):
    return [str(f) for f in [*run.glob("blind/*.md"), *run.glob("final/*.md")] if re.search(r"REFUTED|NARROWED|SURVIVES|IDEAgent|fresh|plain|undefined|None|\bD\d\d\b|original draft", f.read_text())]


# ------------------------------------------------------------------ parts

def part_calls():
    """SKILL.md says how it is called, and nothing of the old modes is left"""
    t = (SKILL / "SKILL.md").read_text()
    head, body = t.split("---")[1], t.split("---", 2)[2]
    words = len(line(head, "description: ").split())
    ok(f"the description is short ({words} words) and safe as YAML", words <= 70 and ": " not in line(head, "description: "))
    ok("it names when to use it and when not", all(x in head for x in ("/idea TOPIC NUMBER", "ask for research ideas", "own idea tested", "continue or list", "Not for ordinary brainstorming", "product features")))
    ok("the form is TOPIC NUMBER, in the hint and in the table", 'argument-hint: "TOPIC NUMBER' in head and "| `/idea TOPIC NUMBER`, for example `/idea sparse attention 8` |" in body and "| `/idea TOPIC` | 5 ideas |" in body)
    ok("words and numbers that belong to a topic are named", all(x in body for x in ("eight ideas on sparse attention", "ImageNet 1k", "GPT-4 agents", "the 3-body problem", "2027 benchmarks", "quick, deep or low belong to the topic")))
    ok("test, continue and list are still there", all(x in body for x in ("`/idea test MY IDEA`", "`/idea continue`", "`/idea list`")))
    ok("no modes, no effort levels", not re.search(r"xhigh|--effort|--mode|CLAUDE_EFFORT|normal run|deep run|quick run", t))
    named = set(re.findall(r"scripts/([\w.]+)", t))
    ok("every script it names exists", named and all((SKILL / "scripts" / n).exists() for n in named), named)
    everything = "\n".join(f.read_text(errors="ignore") for f in SKILL.rglob("*") if f.is_file() and "__pycache__" not in f.parts and not f.name.startswith("selftest"))
    ok("nothing is signed", not re.search(r"Co-Authored-By|Generated with|noreply@anthropic", everything))
    root = CHECKOUT or SKILL
    # (written so that the patterns do not find themselves)
    private = {"a home folder": r"/(?:home|Users)/\w[\w.-]*", "an e-mail address": r"[\w.+-]+@[\w-]+\.[a-z]{2,}",
               "a time zone": r"\b(?:Africa|America|Antarctica|Asia|Atlantic|Australia|Europe|Indian|Pacific)/[A-Z][a-z]\w*|\b(?:[BCEIJKMP][SD]T|CES[T]|AE[SD]T|NZ[SD]T|MS[K]|HK[T]|SG[T])\b|\d[+-](?!00:00)\d\d:\d\d\b"}
    for what, pattern in private.items():
        found = [f"{f.relative_to(root)}: {m[0]}" for f in root.rglob("*") if f.is_file() and not {".git", "__pycache__"} & {*f.parts} for m in re.finditer(pattern, f.read_text(errors="ignore"))]
        ok(f"nobody's {what[2:].strip()} is in here", not found, found[:8])
    behind = [f"{f.name}: {c}" for f in root.rglob("*.md") for c in re.findall(r"(?:^|`)(?:python3|bash|sh|curl|rm|git|claude|\./)[^`\n]*\s#[^`\n]*", f.read_text(), re.M)]
    ok("no remark stands behind a command: some shells take its words as part of the command", not behind, behind)
    ok("where the Workflow tool is missing it names the switch, and it passes on what estimate.py says first", "switch on \"Dynamic workflows\" in `/config`" in body and "`say_first`, tell them that first" in body)
    ok("it reads the user's own file, and only if there is one", "Read `~/.local/share/idea/me.md` first if it exists" in body)
    ok("numbers come from estimate.py, not from SKILL.md", not re.search(r"\d+ to \d+ (min|h)|\d%", body))


CASES = [("sparse attention 8", "sparse attention", 8), ("sparse attention", "sparse attention", 5), ("eight ideas on sparse attention", "sparse attention", 8), ("8 sparse attention", "sparse attention", 8),
         ("ImageNet 1k", "ImageNet 1k", 5), ("GPT-4 agents", "GPT-4 agents", 5), ("the 3-body problem", "the 3-body problem", 5), ("2027 benchmarks", "2027 benchmarks", 5),
         ("the 3-body problem 12", "the 3-body problem", 12), ("GPT-4 agents, three ideas", "GPT-4 agents", 3), ("Llama 3", "Llama 3", 5), ("quick deep learning for low resource languages 4", "quick deep learning for low resource languages", 4),
         ("test-time compute", "test-time compute", 5), ("list decoding 6", "list decoding", 6)]


def part_ask():
    """A model reads section 1 of SKILL.md and says which number is the count"""
    section = (SKILL / "SKILL.md").read_text().split("## 1. What is wanted")[1].split("## 2.")[0]
    prompt = ("These are the rules of a slash command:\n" + section + "\nFor each request below, say what topic and how many ideas you would put into the question. Answer with one JSON list of [topic, number] "
              "pairs in the same order and nothing else.\n" + "\n".join(f"/idea {c[0]}" for c in CASES))
    p = subprocess.run(["claude", "-p", prompt, "--no-session-persistence", "--tools", ""], cwd="/tmp", stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240)
    found = re.search(r"\[.*\]", p.stdout, re.S)
    got = json.loads(found[0]) if found else []
    ok("a model answered for every request", len(got) == len(CASES), p.stdout[-600:] + p.stderr[-300:])
    for (asked, topic, count), g in zip(CASES, got):
        ok(f"/idea {asked}  ->  {count} on {topic}", g[1] == count and g[0].lower().strip(" .") in (topic.lower(), topic.lower().removeprefix("the ")), g)


def ask(*a, **env):
    return json.loads(sh(SKILL / "scripts/estimate.py", *a, env=env))


def part_question():
    """The question before a run, the numbers in it, and what they are learned from"""
    sys.path.insert(0, str(SKILL / "scripts"))
    import estimate
    q = ask("--topic", "sparse attention")
    one = q["ask"]["questions"][0]
    print("      " + one["question"] + "".join(f"\n        [{o['label']}] {o['description']}" for o in one["options"]))
    ok("topic, ideas, drafts, time, share and the week so far are in it", all(x in one["question"] for x in ("5 research ideas", "sparse attention", "10 drafts", "Up to 7", "best 5", "Estimate: ", "% of your weekly limit", "12% of the week", "Jan 5, 4pm", "go to the last line and type it there")), one["question"])
    asked_claude = set((TOP / "bin/claude.asked").read_text().splitlines())
    ok("it asks Claude Code two things, and leaves no chat behind", asked_claude == {"auth status", "-p /usage --no-session-persistence"}, asked_claude)
    ok("four options, the first recommended, each with a time and a share", [o["label"] for o in one["options"]] == ["Start (Recommended)", "Deeper, slower run", "Smaller, faster run", "Don't start"]
       and all(re.search(r"(minutes|hours?), .*%", o["description"]) for o in one["options"][:3]))
    ok("it fits the tool: a short header, one choice", len(one["header"]) <= 12 and one["multiSelect"] is False and set(one) == {"question", "header", "multiSelect", "options"})
    ok("each yes says how to start", q["start_with"] == {"Start (Recommended)": "--ideas 5", "Deeper, slower run": "--kind deeper --ideas 5", "Smaller, faster run": "--kind smaller --ideas 3"}, q["start_with"])
    ok("it shows how the request was read", "5 research ideas on “ImageNet 1k”" in ask("--topic", "ImageNet 1k")["ask"]["questions"][0]["question"] and "8 research ideas on “sparse attention”" in ask(8, "--topic", "sparse attention")["ask"]["questions"][0]["question"])
    for n, drafts in ((2, 4), (20, 40)):
        t = ask(n, "--topic", "t")
        ok(f"{n} ideas: {drafts} drafts", f"write {drafts} drafts" in t["ask"]["questions"][0]["question"] and f"Up to {min(n + 2, drafts)} " in t["ask"]["questions"][0]["question"], t)
    t = ask(50, "--topic", "t")
    ok("50 becomes 20 and that is said", "20 research ideas" in t["ask"]["questions"][0]["question"] and "2 to 20" in t["say_first"])
    ok("1 becomes 2", "2 research ideas" in ask(1, "--topic", "t")["ask"]["questions"][0]["question"])
    t = ask("--test", "Tired ants walk further")
    ok("a test of an own idea has its own question and options", "Test your idea “Tired ants" in t["ask"]["questions"][0]["question"] and list(t["start_with"].values()) == ["--kind test", "--kind test-deeper", "--kind test-smaller"], t)
    def size(text):  # the middle of "about 0.8%" or "1 to 2.5%"; the figures themselves may change with every new measurement
        m = re.search(r"([\d.]+)(?: to ([\d.]+))?% of your weekly limit", text)
        return (float(m[1]) + float(m[2] or m[1])) / 2 if m else 0
    usual = size(one["question"])
    t = ask("--topic", "t", "--bulk", "opus")
    ok("on a dearer model: said, passed on, and dearer", "own weekly limit (5% used)" in t["ask"]["questions"][0]["question"] and all("--bulk opus" in v for v in t["start_with"].values()) and 1.4 * usual <= size(t["ask"]["questions"][0]["question"]) <= 3 * usual, t)
    # another plan holds more or less, and some do not say
    asked = lambda plan, *a: ask(*(a or ("--topic", "t")), FAKE_PLAN=plan if plan == "fail" else json.dumps({"loggedIn": True, **plan}))["ask"]["questions"][0]
    for plan, times in (({"subscriptionType": "max", "planTier": "max_20x"}, 1), ({"subscriptionType": "max", "planTier": "max_5x"}, 2), ({"subscriptionType": "pro", "planTier": None}, 10)):
        q = asked(plan)["question"]
        ok(f"{plan['planTier'] or plan['subscriptionType']}: {times} times the share of Ultra ({size(q):g}%)", 0.7 * times * usual <= size(q) <= 1.5 * times * usual, q)
    for plan in ({"subscriptionType": "team", "planTier": "max_5x"}, {"subscriptionType": "enterprise"}, {"authMethod": "oauth_token", "apiProvider": "firstParty"}, "fail"):
        q = asked(plan)["question"]
        ok(f"{plan if plan == 'fail' else plan.get('subscriptionType') or plan['authMethod']}: the share is not known, and that is said", "a share of your weekly limit that is not known for this plan (on Ultra, about" in q, q)
    ok("a cloud provider is paid per token", "fresh input tokens" in asked({"authMethod": "third_party", "apiProvider": "bedrock"})["question"])
    t = asked({"authMethod": "api_key", "apiProvider": "firstParty"})
    ok("paying per token: tokens instead of a share, and no weekly meter", re.search(r"about as much as \d+ million fresh input tokens\.", t["question"]) and "week" not in t["question"] and "million" in t["options"][1]["description"], t)
    # the weekly meter in other words, or not at all
    for text, want in (("Weekly limit\n  ████ 41% used\n  Resets Jan 5 at 4pm", "41% of the week is used so far; it starts again Jan 5 at 4pm."), ("This week you have 30 percent left", "70% of the week is used so far."),
                       ("Current session: 12% used\nCurrent week: 55.4% used", "55% of the week is used so far."), ("Usage looks fine.", "could not be read"), ("fail", "could not be read"), ("hang", "could not be read")):
        got = json.loads(sh(SKILL / "scripts/estimate.py", "--topic", "t", env={"FAKE_USAGE": text, "IDEA_USAGE_TIMEOUT": "2"}))["ask"]["questions"][0]["question"]
        ok(f"meter says {text!r}"[:70], want in got and "Estimate: " in got, got)
    got = json.loads(sh(SKILL / "scripts/estimate.py", 20, "--topic", "t", env={"FAKE_USAGE": "Current week (all models): 98% used"}))["ask"]["questions"][0]["question"]
    ok("too little left of the week is said", "may not fit into what is left" in got, got)
    reads = [round(estimate.more_to_read(22, level), 2) for level in ("low", "medium", "xhigh", "max")]
    ok("a scorer's reading is measured against the ideas that the table's scorers read", reads == [5.5, 5.5, 2.75, 2.75], reads)
    if CHECKOUT:  # what README.md promises is what the scripts say
        t = (CHECKOUT / "README.md").read_text()
        for row, a, i in (("2 ideas", (2, "--topic", "t"), 0), ("5 ideas", (5, "--topic", "t"), 0), ("5 ideas, deeper", (5, "--topic", "t"), 1), ("3 ideas, smaller", (5, "--topic", "t"), 2), ("20 ideas", (20, "--topic", "t"), 0), ("a test of your own idea", ("--test", "t"), 0)):
            cells = [re.search(r"([\d.]+ to [\d.]+ \w+|about [\d.]+ \w+), (.*) of the week\.$", asked({"subscriptionType": p}, *a)["options"][i]["description"]) for p in ("ultra", "max", "pro")]
            want = f"| {row} | {cells[0][1]} | " + " | ".join(c[2] for c in cells) + " |"
            ok(f"README.md: {want}", want in t)
        tokens = estimate.price(estimate.steps("standard", 5), "medium")
        ok(f"README.md: {tokens:.1f} million tokens", f"about as much as {int(tokens)} to {int(tokens) + 1} million input tokens" in t)

    # learning from finished runs: ten minutes for every helper, five for the copy between the steps
    def finished(slug, kind="standard", took=10, before=10, after=12):
        run, at, lines = new(slug, "--kind", kind), datetime(2026, 3, 2, 9).astimezone(), []
        info = json.loads((run / "run.json").read_text())
        info |= {"started": at.isoformat(), "week_before": {"used": before, "resets": "Jan 5, 4pm"}}
        (run / "run.json").write_text(json.dumps(info))
        for step, phases in (("quick", {"Look around": 2, "Directions": 1, "Write": 10, "Check": 4, "Choose": 1}), ("second", {"Second check": 4}), ("scores", {"Score": 3})):
            start = at + timedelta(minutes=5)
            at = start + timedelta(minutes=took * len(phases))
            lines.append({"step": step, "tokens": 1, "from": f"{slug}{step}", "start": start.isoformat(), "end": at.isoformat(), "phases": {p: {"minutes": [took] * n, "tokens": 100000 * n} for p, n in phases.items()}})
        lines.append({"step": "whole run", "start": info["started"], "end": (at + timedelta(minutes=5)).isoformat(), "week_after": {"used": after, "resets": "Jan 5, 4pm"}})
        (run / "costs.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lines))
        (run / "RESULTS.md").write_text("done")
        sh(run / "kit/log.py", run, "--topic", slug)
        return run
    finished("measured one")
    t = ask("--topic", "t")
    ok("after one measured run it no longer says estimate", "Going by 1 earlier run:" in t["ask"]["questions"][0]["question"] and "Estimate" not in t["ask"]["questions"][0]["question"], t["ask"])
    first = t["ask"]["questions"][0]["question"]
    for n in range(2, 7):
        finished(f"measured {n}")
    t = ask("--topic", "t")["ask"]["questions"][0]["question"]
    ok("with enough runs their minutes count alone (about 90 here)", re.search(r"Going by 6 earlier runs: (1\.5 to 2 hours|1\.5 to 2\.5 hours|about 1\.5 hours)", t), first + "\n" + t)
    ok("a kind that never ran still says estimate", "Estimate: " in ask("--test", "x")["ask"]["questions"][0]["question"])
    no_runs()
    for n in range(1, 5):
        finished(f"cheap {n}", after=10)
    t = ask("--topic", "t")["ask"]["questions"][0]
    share = float(re.search(r"about ([\d.]+)% of your weekly limit", t["question"])[1])
    ok("if the meter does not move, the share goes down", share < 0.7, t["question"])
    no_runs()


def part_whole():
    """Whole standard runs for 2, 5 and 20 ideas, from the first call to the report"""
    for n, writers, quick, second in ((2, 4, 2, 2), (5, 10, 4, 4), (20, 40, 14, 11)):
        run = new(f"Whole {n}", "--ideas", str(n), "--have", "two people, an ordinary computer")
        kit = {f.name for f in (run / "kit").iterdir()}
        ok(f"{n} ideas: the kit is complete", {"limited.sh", "quick.js", "second.js", "score.js", "status.py", "funnel.py", "estimate.py", "standard.md", "common.md", "rubric.md", "lessons.md"} <= kit and not any(k.startswith("selftest") for k in kit), kit)
        first = status(run)
        ok("  status names the instructions, and how long it takes", f"follow: {run}/kit/standard.md" in first and re.search(r"^left: .*(minutes|hours).*% of the week( \(estimate\))?$", first, re.M), first)
        seen, text = drive(run)
        ok("  three workflows, then the report", names(seen) == ["quick", "second", "score"] and line(text, "next: ") == "report", names(seen))
        q, s, r = (x[2]["count"] for x in seen)
        ok(f"  helpers: {q} {s} {r}", (q["Write"], q["Check"], q["Directions"], q["Choose"], s["Second check"], r["Score"]) == (writers, quick, 1, 1, second, 3) and q["Look around"] == (4 if n == 20 else 2), (q, s, r))
        ok("  everybody works at medium", all(set(x[2]["efforts"]) == {"medium"} for x in seen), [x[2]["efforts"] for x in seen])
        ranking, key = json.loads((run / "ranking.json").read_text()), json.loads((run / "blind-key.json").read_text())
        ok(f"  {min(n + 2, len(key))} at most went to the second check, {len(ranking)} were ranked", len(key) <= n + 2 and n <= len(ranking) <= n + 2, len(key))
        ok("  readers cannot see who wrote what or what was said", not leaks(run), leaks(run))
        brief = (run / "judge-brief.md").read_text()
        ok("  the brief for the checkers is filled in", "<<" not in brief and f"topic of Whole {n}" in brief and "an ordinary computer" in brief and len(re.findall(r"^\| T\d", brief, re.M)) == 3, brief[:900])
        costs = [json.loads(l) for l in (run / "costs.jsonl").read_text().splitlines()]
        ok("  every step has a start, an end and its helpers' minutes", all(c["start"] < c["end"] and sum(len(p["minutes"]) for p in c["phases"].values()) == c["agents"] for c in costs), costs[0])
        finish(run)
        last = json.loads((run / "costs.jsonl").read_text().splitlines()[-1])
        ok("  the run is closed with its time and the meter", last["step"] == "whole run" and last["week_after"]["used"] == 12 and json.loads((run / "run.json").read_text())["week_before"]["used"] == 12, last)
        ok("  the index calls it by its size", f"{n} ideas: **topic of Whole {n}**" in sh(SKILL / "scripts/log.py", "--list"))
    run = new("Rules", "--ideas", "2")
    info = json.loads((run / "run.json").read_text())
    info["common"]["rules"] = "speak softly"
    (run / "run.json").write_text(json.dumps(info))
    call = json.loads(line(status(run), "call: ")[9:-1])
    ok("a project's own rules go into every call", call["args"]["rules"] == "speak softly")
    me = TOP / "index/me.md"
    me.write_text("# About me\n\nInterests: many\n- Rules for helpers: never touch the photos.\n")
    run = new("Me", "--ideas", "2")
    rules = json.loads(line(status(run), "call: ")[9:-1])["args"]["rules"]
    ok("the rules in me.md are added to the usual ones", rules.startswith("no commits") and rules.endswith("run folder, never touch the photos"), rules)
    where = lambda: subprocess.run([sys.executable, "-c", "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import new_run; print(new_run.IDEAGENT)", str(SKILL / "scripts")], capture_output=True, text=True,
                                   env={k: v for k, v in ENV.items() if k != "IDEAGENT_HOME"}).stdout.strip()
    for wrote, folder in (("IDEAgent: ~/src/IDEAgent", "~/src/IDEAgent"), ("- **IDEAgent:** `~/my tools/IDEAgent` (the pinned one)", "~/my tools/IDEAgent"), ("ideagent: /opt/IDEAgent  shared", "/opt/IDEAgent"), ("I like IDEAgent: it is nice", "~/.local/share/ideagent"), ("IDEAgent:", "~/.local/share/ideagent")):
        me.write_text(f"Interests: many\n{wrote}\nMore: text\n")
        ok(f"me.md says {wrote!r}", where() == str(Path(folder).expanduser()), where())
    me.unlink()
    run = new("Known", "--ideas", "2")
    (run / "on-the-table.md").write_text("- an idea from an earlier run\n")
    ok("ideas that exist already reach the directions and the checkers", '"avoid": "on-the-table.md"' in status(run))
    drive(run)
    ok("  and the list for a later top-up keeps them", "an idea from an earlier run" in (run / "taken.md").read_text() and "Card 1" in (run / "taken.md").read_text())
    ok("too many or too few ideas are refused", "2 to 20" in sh(SKILL / "scripts/new_run.py", "x", "--topic", "t", "--ideas", "30", "--base", BASE, fail=True) and "2 to 20" in sh(SKILL / "scripts/new_run.py", "x", "--topic", "t", "--ideas", "1", "--base", BASE, fail=True))


def part_lost():
    """Helpers that give no answer"""
    def quick(scenario, n=5):
        run = new("Lost", "--ideas", str(n))
        call = json.loads(line(status(run), "call: ")[9:-1])
        out, seen = play(call["scriptPath"], call["args"], scenario)
        return run, result(out), " ".join(seen["logs"]), seen
    _, r, logs, _ = quick("kill:^look. settled")
    ok("one of two searches is lost: it goes on and says so", len(r["cards"]) == 10 and "only 1 of 2 searches" in logs)
    _, r, logs, _ = quick("kill:^look")
    ok("both searches are lost: it stops", r["ended"] == "FAILED" and "searches" in r["note"], r)
    _, r, logs, _ = quick("kill:^directions")
    ok("no directions: the writers start from what the search found", len(r["cards"]) == 10 and "0 of 8 directions" in logs and "leaves open" in r["directions"][-1]["direction"] + r["directions"][4]["direction"], logs[:900])
    _, r, logs, _ = quick("kill:^writer [135]$")
    ok("three writers are lost: seven drafts go on", len(r["cards"]) == 7 and "7 of 10 writers" in logs)
    _, r, logs, _ = quick("kill:writer")
    ok("all writers are lost: it stops", r["ended"] == "FAILED")
    _, r, logs, seen = quick("kill:^check 1.5.9:1")
    ok("a lost checker is replaced once", r["unchecked"] == [] and len(r["results"]) == 10 and "checking again" in logs and seen["count"]["Check"] == 5, logs[-900:])
    run, r, logs, seen = quick("kill:^check 1")
    ok("lost twice: its drafts are named and left out", r["unchecked"] == [1, 5, 9] and "NOT CHECKED: 1, 5, 9" in logs and not {1, 5, 9} & set(r["order"]), logs[-900:])
    _, r, logs, _ = quick("kill:^check")
    ok("all checkers are lost: it stops", r["ended"] == "FAILED")
    _, r, logs, _ = quick("kill:^choose$")
    ok("no order: ideas that stand as written go first", "NO ORDER" in logs and r["order"][0] in (4, 6, 8, 10) and len(r["order"]) == 8, r["order"])
    _, r, logs, _ = quick("repeat")
    ok("a repeat does not go on", r["repeats"] == [{"card": 3, "same_as": 1}] and 3 not in r["order"] and 1 in r["order"], r["order"])
    for scenario, says in (("no-helper", "did not start"), ("silent-helper", "no answer from the light helper")):
        _, r, logs, _ = quick(scenario)
        ok(f"{scenario}: the ordinary helper takes over", len(r["cards"]) == 10 and says in logs)
    run = new("Lost later")
    seen, text = drive(run, ["", "kill:^recheck.*P01:1", "kill:^scorer 2"])
    ok("a lost second checker is replaced, two scorers are enough", names(seen) == ["quick", "second", "score"] and seen[1][2]["count"]["Second check"] == 5 and "2 of 3 scorers answered" in text, text[-900:])
    run = new("Lost twice")
    seen, text = drive(run, ["", "kill:^recheck.*P01,stand:20"])
    ok("lost twice, but five others stand: they are scored, and the lost ones are listed", names(seen) == ["quick", "second", "score"] and len(json.loads((run / "ranking.json").read_text())) == 5 and text.count("ranked below the ones that went on") >= 1, text[-1500:])
    run = new("Lost scorer")
    seen, text = drive(run, ["", "", "kill:^scorer 2:1"])
    ok("a lost scorer is replaced once", seen[2][2]["count"]["Score"] == 4 and "3 of 3 scorers answered" in text, text[-900:])
    run = new("Lost scorers")
    seen, text = drive(run, ["", "", "kill:^scorer", ""])
    ok("all scorers lost: the call is offered again", names(seen) == ["quick", "second", "score", "score"] and line(text, "next: ") == "report", names(seen))
    run = new("Lost start")
    seen, text = drive(run, ["kill:^look", ""])
    ok("a failed start is offered again, and its cost is kept", names(seen)[:2] == ["quick", "quick"] and '"ended": "FAILED"' in (run / "costs.jsonl").read_text())


def part_short():
    """Rounds in which too few survive"""
    for n, left, more, checks in ((5, 3, 4, 2), (2, 1, 2, 1), (20, 12, 16, 6)):
        run = new(f"Short {n}", "--ideas", str(n))
        call = json.loads(line(status(run), "call: ")[9:-1])
        seen, text = drive(run, [f"left:{left}"])
        ok(f"{n} wanted, {left} left: one top-up round of {more}", names(seen) == ["quick", "quick", "second", "score"] and seen[1][1]["fresh"] == more and seen[1][1]["topUp"] and seen[1][2]["count"].get("Look around") is None and seen[1][2]["count"]["Check"] == checks, (names(seen), seen[1][1], seen[1][2]["count"]))
        drafts = [d["id"] for d in json.loads((run / "drafts.json").read_text())]
        ok("  new numbers, old drafts untouched", drafts == [f"D{i:02d}" for i in range(1, 2 * n + more + 1)] and call["args"]["start"] == 0 and seen[1][1]["start"] == 2 * n, drafts)
        ranking = json.loads((run / "ranking.json").read_text())
        ok(f"  and {len(ranking)} are ranked", n <= len(ranking) <= n + 2 and not leaks(run), len(ranking))
        finish(run)
    run = new("Never enough")
    seen, text = drive(run, ["left:2", "left:1"])
    ok("still too few after the top-up: what survived goes on, nothing is padded", names(seen) == ["quick", "quick", "second", "score"] and "ONLY 3 OF 5" in text and "top-up round" in text and len(json.loads((run / "ranking.json").read_text())) == 3, text[-1500:])
    run = new("Nothing")
    seen, text = drive(run, ["left:0", "left:0"])
    ok("nothing survives: straight to the report, with the reasons", names(seen) == ["quick", "quick", "save.py"] and line(text, "next: ") == "report" and "Nothing to rank" in text and "ONLY 0 OF 5" in text and text.count("REFUTED") == 20, (names(seen), text[-1200:]))
    run = new("Reserve")  # 8 of 10 pass, 7 go on, 4 stand: the eighth is there already, and with it 5 could be left
    seen, text = drive(run, ["", "stand:4", "stand:9"])
    ok("too few stand after the second check: first the one that was held back", names(seen) == ["quick", "second", "second", "score"] and len(seen[2][1]["ids"]) == 1 and len(json.loads((run / "ranking.json").read_text())) == 5, (names(seen), seen[2][1]))
    run = new("Reserve gone")
    seen, text = drive(run, ["", "stand:2", "stand:2", "", "stand:20"])
    ok("then the top-up round, and never a second one", names(seen) in (["quick", "second", "quick", "second", "score"], ["quick", "second", "second", "quick", "second", "score"]) and names(seen).count("quick") == 2, names(seen))
    ok("  its call leaves out the search and names the old ideas", next(s for s in seen[1:] if s[0] == "quick.js")[1]["avoid"] == "taken.md" and "Paper" not in line(text, "next: "))
    run = new("Top-up fails")
    seen, text = drive(run, ["left:3", "kill:writer", "kill:writer", ""])
    ok("a top-up that fails twice is given up, and three ideas go on", names(seen) == ["quick", "quick", "quick", "save.py", "second", "score"] and "ONLY 3 OF 5" in text, (names(seen), text[-600:]))


    run = new("Taken back")  # the copy finds that the reason for a fall does not hold
    seen, text = drive(run, ["", ""], steps=2)
    second = json.loads((run / "second.json").read_text())
    fell = next(c for c in second["checks"] if c["stands"] == "falls")
    fell["stands"] = "stands after changes"
    (run / "second.json").write_text(json.dumps(second))
    text = sh(run / "kit/save.py", run, "second")
    ok("an idea that is taken back is scored with the others", line(text, "next: ") == "scores" and fell["id"] in json.loads(line(text, "call: ")[9:-1])["args"]["ids"] and (run / f"final/{fell['id']}.md").exists(), text[-900:])


    run = new("Cut off")  # the workflow finished, but the copy that started it was gone
    call = json.loads(line(status(run), "call: ")[9:-1])
    out, _ = play(call["scriptPath"], call["args"])
    d = json.loads(out.read_text())
    d["summary"] = re.search(r"description: '([^']*)'", (run / "kit/quick.js").read_text())[1]
    tasks = TOP / "tmp/claude-1000/p/cut/tasks"
    tasks.mkdir(parents=True)
    (tasks / "wcut.output").write_text(json.dumps(d))
    seen, text = drive(run)
    ok("a finished result that nobody saved is saved, not made again", names(seen) == ["save.py", "second", "score"] and len(json.loads((run / "quick.json").read_text())["rounds"][0]["cards"]) == 10, names(seen))
    run = new("Cut in the bookkeeping")
    drive(run, steps=1)
    for gone in ("judge-brief.md", "blind-key.json", "blind-numbers.json"):
        (run / gone).unlink()
    shutil.rmtree(run / "blind")
    seen, text = drive(run)
    ok("bookkeeping that was cut off is done again", names(seen) == ["save.py", "second", "score"] and line(text, "next: ") == "report", names(seen))


def part_smaller():
    """The smaller run stops after the quick check"""
    run = new("Small", "--kind", "smaller", "--ideas", "3")
    seen, text = drive(run)
    ok("one workflow, then the report", names(seen) == ["quick"] and line(text, "next: ") == "report" and "second check" not in text and "Nothing survived" not in text, text)
    ok("the ideas are in quick.json, in order", len(json.loads((run / "quick.json").read_text())["rounds"][0]["order"]) >= 3)
    finish(run)
    ok("the index says so", "3 ideas, smaller run" in sh(SKILL / "scripts/log.py", "--list"))
    run = new("Small short", "--kind", "smaller", "--ideas", "3")
    seen, text = drive(run, ["left:1"])
    ok("it has a top-up round too", names(seen) == ["quick", "quick"] and seen[1][1]["fresh"] == 4, names(seen))


FINAL = {k: "" for k in ("example", "question", "why_unknown", "hypothesis", "rivals", "predictions", "design", "analysis_plan", "outcomes", "smallest_version", "pilot", "cost", "others_can_reuse")} | {"title": "T"}


def V(i, verdict="NARROWED", **kw):
    return {"id": i, "verdict": verdict, "merged_into": "", "in_one_sentence": f"idea {i}", "closest": [{"work": "W", "read": "abstract", "passage": "p", "what_it_does": "does", "leaves_open": "LEAVES"}], "searches": f"searched {i}",
            "simulations": "", "answered_by": "", "weakest_point": "wp", "what_changed": "", "final": {**FINAL, **kw}}


def C(p, stands="stands", **kw):
    return {"id": p, "claims": [], "new_neighbours": [], "searches": "more", "novelty_verdict": "still open", "novelty_reason": "r", "loophole": "none", "test": {"what": "ran", "against_if": "x", "settings": "s", "result": "res", "script": "s.py",
            "reading": "unclear"}, "amended": [], "changes": "nothing", "stands": stands, "falls_because": "because" if stands == "falls" else "", "bottom_line": "bl", **kw}


def put(run, name, what, fail=False):
    f = TOP / f"m{next(counter)}.output"
    f.write_text(json.dumps({"result": what, "agentCount": 1, "totalTokens": 5, "totalToolCalls": 1, "logs": [f"run folder: {run}"]}))
    return sh(run / "kit/save.py", run, name, f, fail=fail)


def drafts(run, n):
    for folder in ("drafts", "key"):
        (run / folder).mkdir(exist_ok=True)
    ids = [f"D{i:02d}" for i in range(1, n + 1)]
    for d in ids:
        (run / "drafts" / f"{d}.md").write_text(f"draft {d}\n")
    (run / "drafts.json").write_text(json.dumps([{"id": d, "words": 2} for d in ids]))
    (run / "key/writers.json").write_text(json.dumps([{"id": d, "writer": ["ideagent", "fresh", "plain"][i % 3], "source": "s", "about": "a", "skip": "", "marks": {}} for i, d in enumerate(ids)]))


def part_test():
    """The user's own idea"""
    run = new("Mine", "--kind", "test")
    mine, other = TOP / "mine.md", TOP / "mine2.md"
    mine.write_text("Tired ants walk further because they stop updating trails.\n")
    sh(run / "kit/collect.py", run, "--mine", mine)
    mine.write_text("Sleep-deprived ants walk further because they stop updating trails.\n")
    other.write_text("Second idea.\n")
    o = sh(run / "kit/collect.py", run, "--mine", mine, other)
    ok("corrected wording is taken", "Sleep-deprived" in o and "D02" in o, o)
    sh(run / "kit/collect.py", run, "--mine", mine)
    ok("only one draft file is left", [f.name for f in (run / "drafts").iterdir()] == ["D01.md"])
    common = json.loads((run / "run.json").read_text())["common"]
    out, seen = play(run / "kit/check.js", {**common, "own": True, "groups": [{"key": "mine", "ids": ["D01"], "hint": "h"}]})
    ok("the checker works at medium, under the limits", seen["efforts"] == ["medium"] and seen["helpers"] == 1)
    put(run, "checks", [{"key": "g", "ids": [], "verdicts": [V("D01", "REFUTED", title="Refuted: Smith 2024 answers this", question="already answered")]}])
    sh(run / "kit/blind.py", run)
    t = (run / "blind/P01.md").read_text()
    ok("the second checker cannot see the first verdict", "Smith" not in t and "already" not in t and "LEAVES" not in t and "Sleep-deprived ants" in t, t)
    put(run, "second", {"checks": [C("P01", "stands after changes", amended=[{"part": "pilot", "text": "Count steps for ten nights."}])]})
    sh(run / "kit/blind.py", run, "--final")
    t = (run / "final/P01.md").read_text()
    ok("the final text is the user's idea plus the change", "Sleep-deprived ants" in t and "First cheap test, as it should now read\nCount steps" in t and "Smith" not in t, t)
    ok("then the report", line(status(run), "next: ") == "report", status(run))
    mine.write_text("Something else.\n")
    ok("a new wording after the check is refused", "already checked" in sh(run / "kit/collect.py", run, "--mine", mine, fail=True))
    run = new("Mine small", "--kind", "test-smaller")
    ok("the smaller test has no second check", "second check" not in status(run) and "test.md" in status(run))
    ok("the deeper test thinks longer", json.loads((new("Mine deep", "--kind", "test-deeper") / "run.json").read_text())["common"]["effort"] == "xhigh")


def part_deeper():
    """The long pipeline: IDEAgent's drafts are made up, the rest is played through"""
    sys.path.insert(0, str(SKILL / "scripts"))
    os.environ["IDEAGENT_HOME"] = IDEAGENT
    import new_run
    if new_run.problem(new_run.IDEAGENT):
        return print(f"      skipped: IDEAgent at {new_run.IDEAGENT} is {new_run.problem(new_run.IDEAGENT)}")
    ENV["IDEAGENT_HOME"] = str(new_run.IDEAGENT)
    K = (run := new("Deep", "--kind", "deeper")) / "kit"
    info = json.loads((run / "run.json").read_text())
    ok("five ideas from twelve drafts by three kinds of writer, at xhigh", info["split"] == {"ideagent": 5, "fresh": 5, "plain": 2} and info["want"] == 5 and info["common"]["effort"] == "xhigh", info)
    step = lambda: line(status(run), "next: ")
    flow = lambda wf, name, scenario="", **a: (lambda out: (sh(K / "save.py", run, name, out), out)[1])(play(K / wf, {**info["common"], **a}, scenario)[0])
    ok("first the brief", step() == "brief")
    ok("status names the instructions", f"follow: {run}/kit/deeper.md" in status(run))
    flow("scan.js", "scan", "kill:^scan.b", topic="t", facets=[{"key": k, "ask": "x"} for k in "abc"])
    flow("scan.js", "scan", topic="t", facets=[{"key": "b", "ask": "x"}])
    scan = json.loads((run / "scan.json").read_text())
    ok("a corner scanned again is added", [s["facet"] for s in scan["searches"]] == ["a", "c", "b"] and scan["missing"] == [], scan["missing"])
    (run / "papers.json").write_text(json.dumps([{"id": f"20{i:02d}.0{i:04d}", "title": f"Paper {i}", "abstract": "word " * 60} for i in range(1, 27)]))
    for f in ("brief.md", "judge-brief.md"):
        (run / f).write_text(re.sub(r"<<.*?>>", "filled in", (run / f).read_text(), flags=re.S))
    sh(K / "build.py", run, "--name", "Coral reefs")
    ok("twelve packets, then IDEAgent's drafts", len(list((run / "fresh").glob("packet-*.md"))) == 12 and step().startswith("IDEAgent's drafts"), step())
    (run / "gen/tool-output").mkdir(parents=True, exist_ok=True)
    rows = [{"id": f"i{n}", "lineage_id": f"l{n}", "signature": {"problem": f"p{n}"}, "rubric_assessment": [], "soundness_rationales": [], "duplicate_ids": [], "outcome": "accepted", "soundness_fatal": n == 5, "idea_text": f"IDEAgent text {n}",
             "non_obviousness": 1, "mechanism_clarity": 1, "soundness_100": 70, "feasibility": 1, "diversity_score": 1} for n in range(1, 6)]
    (run / "gen/tool-output/candidates_x.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
    (run / "gen/steps.log").write_text(json.dumps({"status": "COMPLETE", "drafts": 5}) + "\n")
    ok("then the fresh writers", step() == "fresh and plain drafts", step())
    for scenario, five in (("kill:^write out. Card (1|3)$", True), ("kill:^pick$", True), ("no-helper", True), ("silent-helper", True), ("kill:^write out", False)):
        r = result(play(K / "fresh.js", {**info["common"], "keep": 5, "plain": 2}, scenario)[0])
        ok(f"fresh.js with {scenario}", len(r["full"]) == 5 if five else r["ended"] == "FAILED", r)
    flow("fresh.js", "fresh", keep=5, plain=2)
    o = sh(K / "collect.py", run)
    ids = [d["id"] for d in json.loads((run / "drafts.json").read_text())]
    ok("eleven go on, the fatally flawed one does not", len(ids) == 11 and "1 left out" in o, o[:300])
    groups = [{"key": f"g{i // 3 + 1}", "ids": ids[i:i + 3], "hint": "h"} for i in range(0, 11, 3)]
    flow("check.js", "checks", "kill:^check.g2", groups=groups)
    ok("a lost checker is named", "NEVER CHECKED" in sh(K / "blind.py", run) and step().startswith("first check (8 of 11)"), step())
    flow("check.js", "checks", groups=[groups[1]])
    ok("then every draft is checked", "NEVER" not in sh(K / "blind.py", run))
    ps = list(json.loads((run / "blind-key.json").read_text()))
    ok("in this kind every survivor goes on", len(ps) == 9, ps)
    flow("second.js", "second", "kill:^recheck.*P03", ids=ps)
    missing = json.loads(re.search(r"NO SECOND CHECK: (\[.*?\])", sh(K / "blind.py", run, "--final"))[1])
    flow("second.js", "second", ids=missing)
    left = json.loads(re.search(r"to score: (\[.*\])", sh(K / "blind.py", run, "--final"))[1])
    ok("one falls, the rest are scored", len(left) == len(ps) - 1 and step() == "scores", (left, step()))
    flow("score.js", "scores", "kill:^scorer 2", ids=left)
    o = sh(K / "table.py", run)
    ok("the table marks where the five end", "2 of 3 scorers" in o and "the user asked for 5" in o and step() == "report", o)
    ok("readers cannot see who wrote what", not leaks(run), leaks(run))
    finish(run)
    ok("the index names it", "5 ideas, deeper run" in sh(SKILL / "scripts/log.py", "--list"))

    # the bookkeeping, case by case
    run = new("Ids", "--kind", "deeper")
    drafts(run, 12)
    v = [V(f"D{i:02d}") for i in range(1, 13)]
    v[0] = V("D01", title="Why does P99 latency grow?", question="P53 at P95; see https://aclanthology.org/D19-1002 and D10-value; unlike D03, this idea stays.", why_unknown="The draft genome is known. The draft claims more, and this draft's test is new.")
    (run / "checks.json").write_text(json.dumps([{"key": "g", "ids": [], "verdicts": v}]))
    o = sh(run / "kit/blind.py", run)
    t = (run / f"blind/{next(p for p, d in json.loads((run / 'blind-key.json').read_text()).items() if d == 'D01')}.md").read_text()
    ok("only this run's ids are replaced", all(x in t for x in ("P99", "P53", "P95", "D19-1002", "D10-value", "draft genome")) and "unlike another idea, this" in t and "D03" in o and "This idea claims more, and this idea's test" in t, t[:600])
    run = new("Late", "--kind", "deeper")
    drafts(run, 3)
    checks = lambda **kw: (run / "checks.json").write_text(json.dumps([{"key": "g", "ids": [], "verdicts": [V(d, kw.get(d, "NARROWED")) for d in ("D01", "D02", "D03")]}]))
    put(run, "checks", [{"key": "g", "ids": [], "verdicts": [V("D01"), V("D02")]}])
    sh(run / "kit/blind.py", run)
    before = json.loads((run / "blind-key.json").read_text())
    put(run, "checks", [{"key": "h", "ids": ["D03"], "verdicts": [V("D03")]}])
    ok("a late check needs a number", line(status(run), "next: ") == "blind copies", status(run))
    sh(run / "kit/blind.py", run)
    key = json.loads((run / "blind-key.json").read_text())
    ok("old numbers stay", len(key) == 3 and all(key[p] == d for p, d in before.items()))
    ps = list(key)
    put(run, "second", {"checks": [C(ps[0]), C(ps[1])]})
    ok("status: one second check is missing", line(status(run), "next: ") == "second check (2 of 3)", status(run))
    put(run, "second", {"checks": [C(ps[2])]})
    sh(run / "kit/blind.py", run, "--final")
    put(run, "scores", {"table": [{"id": p, "totals": [] if p == ps[1] else [18, 20, 19], "mean": 19, "rank": 1, "pilot": [50], "fit": [4]} for p in ps], "scorers": [{"scorer": 1, "scores": [{"id": p, "scored": True, "novelty": 2, "significance": 2} for p in ps], "ranking": ps}]})
    o = sh(run / "kit/table.py", run)
    ok("an idea without a score is named, no crash", "NOT FINISHED" in o and f"{key[ps[1]]}: no score" in o, o)
    gone = key[ps[1]]
    checks(**{gone: "REFUTED"})
    sh(run / "kit/blind.py", run)
    o = sh(run / "kit/blind.py", run, "--final")
    ok("an idea refuted later leaves", ps[1] not in json.loads((run / "blind-key.json").read_text()) and not (run / f"final/{ps[1]}.md").exists() and "2 ideas to score" in o, o)
    checks()
    sh(run / "kit/blind.py", run)
    ok("if it comes back it has its old number", json.loads((run / "blind-key.json").read_text())[ps[1]] == gone)
    run = new("None", "--kind", "deeper")
    drafts(run, 2)
    (run / "checks.json").write_text(json.dumps([{"key": "g", "ids": [], "verdicts": [V("D01", "REFUTED"), V("D02", "REFUTED")]}]))
    ok("nothing survives: said plainly, on to the table and the report", "Nothing survived" in sh(run / "kit/blind.py", run) and line(status(run), "next: ") == "table" and "Nothing to rank" in sh(run / "kit/table.py", run) and line(status(run), "next: ") == "report", status(run))
    run = new("Writers", "--kind", "deeper")
    (run / "fresh.json").write_text(json.dumps({"full": [], "plain": [{"title": "t", "text": "x"}]}))
    ok("too few fresh drafts are noticed", "fresh writers (0 of 5)" in sh(run / "kit/collect.py", run, fail=True))
    sh(run / "kit/collect.py", run, "--go")
    ok("after --go the unfinished writers no longer hold things up", line(status(run), "next: ").startswith("first check"), status(run))
    tasks = TOP / "tmp/claude-1000/p/s/tasks"
    tasks.mkdir(parents=True)
    (tasks / "wabc.output").write_text(json.dumps({"summary": "Try to refute", "logs": [f"run folder: {run}"], "result": []}))
    (tasks / "wdef.output").write_text(json.dumps({"summary": "another run", "logs": ["run folder: /else"], "result": []}))
    ok("a finished workflow that was never saved is found", status(run).count("FINISHED BUT NOT SAVED") == 1 and "wabc" in status(run))
    put(run, "generate", {"ended": "FAILED"}, fail=True)
    ok("what a stopped workflow cost is logged", (run / "costs.jsonl").read_text().count('"ended": "FAILED"') == 1)


def part_older():
    """Run folders made by the older version, and finding the run to continue"""
    here = TOP / "project"
    (here / "idea-runs").mkdir(parents=True)

    def old(name, **info):
        run = here / "idea-runs" / name
        (run / "kit").mkdir(parents=True)
        common = {"run": str(run), "effort": info["effort"], "helper": "idea-helper"}
        (run / "run.json").write_text(json.dumps({"slug": name, "topic": f"topic of {name}", "created": "2026-03-01", "effort_from": "x", "common": common, **info}))
        return run
    quick, normal = old("old-quick", mode="quick", effort="medium", ideas=5, split={}), old("old-normal", mode="normal", effort="xhigh", ideas=12, split={"ideagent": 5, "fresh": 5, "plain": 2})
    mine, first = old("old-test", mode="test", effort="max", ideas=0, split={}), here / "idea-runs/first"
    drafts(normal, 11)
    before = {f: f.read_bytes() for f in normal.rglob("*") if f.is_file()}
    t = status(normal)
    ok("normal: the next step, the instructions and what is left", line(t, "next: ") == "first check (0 of 11)" and "older-runs.md" in t and re.search(r"^left: .*hours", t, re.M), t)
    rules = json.loads(line(t, "common args: "))["rules"]
    ok("  its helpers get the limits that its kit lacks", f"bash {shlex.quote(str(SKILL / 'scripts/limited.sh'))}\"" in rules and "no GPU work" in rules, rules)
    ok("  looking changes nothing", {f: f.read_bytes() for f in normal.rglob("*") if f.is_file()} == before)
    ok("quick: what is missing", line(status(quick), "next: ") == "topic and directions in quick-input.json" and "quick.js" in status(quick))
    (quick / "quick.json").write_text(json.dumps({"results": []}))
    ok("  then the report", line(status(quick), "next: ") == "report")
    ok("test: at any level", line(status(mine), "next: ") in ("judge brief", "collect the user's idea") and "left: " in status(mine), status(mine))
    first.mkdir()
    (first / "run.json").write_text('{"slug": "x"}')
    ok("a folder that is not there is called that", "is not a folder" in sh(SKILL / "scripts/status.py", here / "gone", fail=True))
    ok("the very first version gives a clear line", "cannot" in sh(SKILL / "scripts/status.py", first, fail=True) or "before runs could be continued" in sh(SKILL / "scripts/status.py", first, fail=True))
    t = sh(SKILL / "scripts/status.py", cwd=here)
    ok("without a name every unfinished run is listed", "3 unfinished runs" in t and all(x in t for x in ("topic of old-quick", "topic of old-normal", "topic of old-test")), t)
    sh(SKILL / "scripts/status.py", normal, "--bulk", "opus")
    ok("the model can be changed", json.loads((normal / "run.json").read_text())["common"].get("bulk") == "opus" and "rules" not in json.loads((normal / "run.json").read_text())["common"])
    sh(SKILL / "scripts/status.py", normal, "--bulk", "none")
    ok("and taken out again", "bulk" not in json.loads((normal / "run.json").read_text())["common"])
    for r in (quick, normal, mine):
        (r / "RESULTS.md").write_text("x")
    ok("nothing unfinished: said so", "no unfinished run" in sh(SKILL / "scripts/status.py", cwd=here, fail=True))
    sh(SKILL / "scripts/log.py", normal, "--topic", "T", "--top", "A; B")
    sh(SKILL / "scripts/log.py", normal, "--kept", "A", "--why", "w")
    sh(SKILL / "scripts/log.py", normal, "--dropped", "A", "--why", "no")
    t = sh(SKILL / "scripts/log.py", "--list")
    ok("the index takes older runs, and the latest word counts", "normal: **T**" in t and "dropped: A" in t and "kept" not in t, t)
    sh(SKILL / "scripts/log.py", mine, "--topic", "logged later that day", "--top", "C")
    t = sh(SKILL / "scripts/log.py", "--list")
    ok("of two runs of one day, the later one comes first", 0 < t.find("logged later that day") < t.find("normal: **T**"), t)


def part_harness():
    """Other agent programs: the same runs through workflow.mjs, with pretend programs as helpers"""
    sys.path.insert(0, str(SKILL / "scripts"))
    import harness
    code = (SKILL / "scripts/workflow.mjs").read_text()
    ok("both scripts know the same programs", set(re.findall(r"^  (\w+): \{", code.split("const HELPERS = {")[1].split("\n}\n")[0], re.M)) == set(harness.PROGRAMS) - {"claude"} | {"custom"})
    for args, name in (("claude --resume x", "claude"), ("/x/bin/opencode serve --stdio", "opencode"), ("node --no-warnings /x/bin/pi -p", "pi"), ("node /x/lib/codex.js exec", "codex"), ("vim pi", ""), ("bash -c claude", ""), ("", "")):
        ok(f"{args!r} is {name or 'no agent program'}", harness.program(args) == name, harness.program(args))
    asks = f"node {shlex.quote(str(SKILL / 'scripts/selftest.mjs'))} --as-helper"
    me = TOP / "index/me.md"
    me.write_text(f"Helper command: {asks}\nHelpers at once: 6\n")
    other = {"IDEA_HARNESS": "elsewhere", "IDEA_RETRY_SECONDS": "0"}
    before = dict(ENV)
    ENV.update(other)
    runner = lambda *a, **env: subprocess.run(["node", str(SKILL / "scripts/workflow.mjs"), *map(str, a)], capture_output=True, text=True, env={**ENV, **env}, cwd=TOP)
    try:
        (TOP / "bin/claude.asked").write_text("")
        q = ask("--topic", "t")["ask"]["questions"][0]["question"]
        ok("the question speaks of tokens, asks Claude nothing, and says whose figures these are", "fresh input tokens" in q and "weekly" not in q and "measured with Claude" in q and not (TOP / "bin/claude.asked").read_text(), q)
        run = new("Elsewhere", "--ideas", "2")
        text = status(run)
        for _ in range(8):
            if line(text, "next: ") == "report":
                break
            call = shlex.split(line(text, "call: "))
            p = subprocess.run(call, capture_output=True, text=True, env=ENV, cwd=TOP)
            again = subprocess.run(call, capture_output=True, text=True, env=ENV, cwd=TOP).stdout if names_of(run) == ["quick-1"] else ""
            if again:
                ok("the same call twice starts one workflow", "running already" in again or "FINISHED" in status(run), again)
            w = subprocess.run([*shlex.split(p.stdout.splitlines()[-1]), "--seconds", "60"], capture_output=True, text=True, env=ENV)
            ok(f"{Path(json.loads((run / 'call.json').read_text())['scriptPath']).name}: started, awaited, finished", p.returncode == 0 and "FINISHED. OUTPUT_FILE is " in w.stdout, p.stdout + p.stderr + w.stdout + w.stderr)
            if w.returncode:
                return
            out = Path(w.stdout.strip().split("OUTPUT_FILE is ")[1])
            wrong = [l for l in json.loads(out.read_text())["logs"] if "NO ANSWER" in l or "threw" in l or "broke off" in l]
            ok("  every helper answered", not wrong, wrong)
            save = shlex.split(line(text, "then: ").split("then: ")[-1])
            text = sh(*(out if x == "OUTPUT_FILE" else x for x in save[1:]))
        ok("a whole run gets to the report", line(text, "next: ") == "report" and json.loads((run / "ranking.json").read_text()), text[-900:])
        ok("  readers cannot see who wrote what", not leaks(run), leaks(run))
        costs = [json.loads(l) for l in (run / "costs.jsonl").read_text().splitlines()]
        ok("  and every step was timed", len(costs) == 3 and all(c["start"] <= c["end"] and c["agents"] for c in costs), costs)
        finish(run)
        # one helper after another that does not do as asked
        call = TOP / "call.json"
        def one(slug, mood, script="score.js", **more):
            run = new(slug, "--ideas", "2")
            call.write_text(json.dumps({"scriptPath": str(run / "kit" / script), "args": {"ids": ["P01", "P02"], **more}}))
            p = runner("start", call, FAKE_MOOD=mood)
            job = shlex.split(p.stdout.splitlines()[-1])[-1]
            return run, Path(job), runner("wait", job, "--seconds", "30")
        read_out = lambda job: json.loads((job / f"{job.name}.output").read_text())
        for mood, says in (("chatty", "an answer with words and a [1] around it is understood"), ("formula", "so is a formula with single backslashes"), ("crash-once", "a program that ends with an error is started again"), ("form-once", "an answer in the wrong form is put right"), ("gap-once", "an answer that lacks a part is asked for anew, not filled up")):
            _, job, _ = one(mood, mood)
            d = read_out(job)
            ok(says, "scorers" in d["result"] and len(d["result"]["scorers"]) == 3 and all(len(t["totals"]) == 3 for t in d["result"]["table"]), d["logs"])
        _, job, _ = one("never", "crash")
        d = read_out(job)
        ok("helpers that never answer: it ends, and the log says why", d["result"]["ended"] == "FAILED" and any("ended with code 9: out of order" in l for l in d["logs"]), d)
        big = new("big", "--ideas", "2")
        call.write_text(json.dumps({"scriptPath": str(big / "kit/quick.js"), "args": {"topic": "x " * 150000, "fresh": 2, "plain": 1}}))
        w = runner("wait", shlex.split(runner("start", call).stdout.splitlines()[-1])[-1], "--seconds", "50")
        ok("a request longer than a command line may be gets through", "FINISHED" in w.stdout and not [l for l in read_out(big / "work/quick-1")["logs"] if "NO ANSWER" in l], w.stdout + w.stderr)
        # cut off and continued
        run = new("cut", "--ideas", "2")
        (run / "final").mkdir()
        call.write_text(json.dumps({"scriptPath": str(run / "kit/score.js"), "args": {"ids": ["P01", "P02"]}}))
        job = shlex.split(runner("start", call, FAKE_MOOD="hang-last").stdout.splitlines()[-1])[-1]
        for _ in range(100):
            if len(list(Path(job).glob("answer-*.json"))) == 2:
                break
            time.sleep(0.1)
        ok("status.py knows that it is still running", "STILL RUNNING: score-1" in status(run), status(run))
        ok("waiting has an end", runner("wait", job, "--seconds", "1").returncode == 3)
        runner("stop", job)
        time.sleep(0.3)
        ok("stop ends it", "CUT OFF" in runner("wait", job).stdout)
        o = runner("start", call)
        runner("wait", job, "--seconds", "30")
        ok("the same call goes on where it was, with the answers it had", "Going on" in o.stdout and read_out(Path(job))["agentCount"] == 3 and (Path(job) / "log.txt").read_text().count("started: ") == 4, (Path(job) / "log.txt").read_text())
        o = runner("check")
        ok("check notices a helper that cannot run commands", o.returncode == 1 and "Helpers do not work here (custom)" in o.stderr, o.stdout + o.stderr)
        me.unlink()
        o = runner("check")
        ok("an unknown program is asked for by name", o.returncode == 1 and "IDEA_HARNESS=" in o.stderr and "Helper command" in o.stderr, o.stderr)
        # what each program prints is read as it should be
        stub = TOP / "programs"
        stub.mkdir()
        J = lambda *events: "\n".join(json.dumps(e) for e in events)
        said = '{"word": "W", "written": true}'
        prints = {"pi": J({"type": "session"}, {"type": "message_end", "message": {"role": "assistant", "content": [{"type": "text", "text": said}], "usage": {"input": 5, "output": 1}, "stopReason": "stop"}}),
                  "opencode": J({"type": "text", "part": {"messageID": "a", "text": "I look."}}, {"type": "text", "part": {"messageID": "b", "text": said}}, {"type": "step_finish", "part": {"tokens": {"input": 5, "output": 1}}}),
                  "codex": J({"type": "item.completed", "item": {"type": "agent_message", "text": said}}, {"type": "turn.completed", "usage": {"input_tokens": 5, "cached_input_tokens": 1, "output_tokens": 1}}),
                  "gemini": "Loaded.\n" + json.dumps({"response": said, "stats": {}}, indent=1), "copilot": said}
        for name, printed in prints.items():
            (stub / name).write_text(f"#!/bin/sh\nread -r x; w=$(cat word.txt); cp word.txt copy.txt; cat > /dev/null\nsed \"s/W/$w/\" <<'END'\n{printed}\nEND\n")
            (stub / name).chmod(0o755)
            o = runner("check", IDEA_HARNESS=name, PATH=f"{stub}:{ENV['PATH']}")
            ok(f"{name}: its answer is found in what it prints", f"Helpers work here: {name}" in o.stdout, o.stdout + o.stderr)
        ENV["IDEA_HARNESS"] = "claude"
        run = new("Moves", "--ideas", "2")
        ENV["IDEA_HARNESS"] = "pi"
        ok("a run can go on in another program", "goes on with pi helpers" in status(run) and "workflow.mjs' start" in line(status(run), "call: ").replace("workflow.mjs start", "workflow.mjs' start"), status(run))
    finally:
        ENV.clear()
        ENV.update(before)
        me.unlink(missing_ok=True)


def names_of(run):
    return sorted(f.name for f in run.glob("work/*"))


def part_limits():
    """The wrapper around helpers' scripts, at small sizes"""
    wrap = lambda *c, **env: subprocess.run(["bash", str(SKILL / "scripts/limited.sh"), *c], capture_output=True, text=True, env={**ENV, **env})
    hog = "b = []\nfor i in range(40): b.append(b'x' * 10 * 2**20)\nprint('got it')"
    p = wrap(sys.executable, "-c", "import os; print(os.environ['CUDA_VISIBLE_DEVICES'] == '', os.nice(0) >= 15); raise SystemExit(7)")
    ok("an ordinary script runs, without a GPU and out of the way, and keeps its exit code", p.stdout.strip() == "True True" and p.returncode == 7, p)
    p = wrap(sys.executable, "-c", hog, IDEA_LIMIT_MB="200")
    ok("400 MB are stopped at 200, with a plain message", p.returncode == 137 and "STOPPED at the memory limit" in p.stderr and "got it" not in p.stdout, p)
    ok("and pass below the limit", "got it" in wrap(sys.executable, "-c", hog, IDEA_LIMIT_MB="900").stdout)
    p = wrap("sleep", "30", IDEA_LIMIT_SECONDS="1")
    ok("a script that takes too long is stopped", p.returncode == 124 and "STOPPED at the time limit" in p.stderr, p)
    bare = TOP / "bare"  # a machine without `timeout` and without systemd, as on macOS
    bare.mkdir()
    for tool in ("bash", "nice", "perl", "sleep", "id", "sed", "echo"):
        if shutil.which(tool):
            (bare / tool).symlink_to(shutil.which(tool))
    p = wrap("sleep", "30", IDEA_LIMIT_SECONDS="1", PATH=str(bare))
    ok("also where there is no timeout command", p.returncode == 142 and "STOPPED at the time limit" in p.stderr, p)
    p = wrap(sys.executable, "-c", hog, IDEA_LIMIT_MB="300", IDEA_LIMIT_NO_SYSTEMD="1")
    ok("without systemd the shell's own limit holds", p.returncode != 0 and "got it" not in p.stdout, p)
    p = wrap("bash", "-c", "ulimit -v; cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/memory.max 2>/dev/null", IDEA_LIMIT_MB="99999")
    ok("the limit is 4 GB and cannot be raised", "4294967296" in p.stdout or "4194304" in p.stdout, p)
    for f in sorted(SKILL.glob("workflows/*.js")):
        t = f.read_text()
        ok(f"{f.name}: every helper hears of the limits", t.count("Start every script of your own with \"bash '${A.run}/kit/limited.sh'\"") == 1 and "4 GB of memory or 10 minutes" in t and t.count("${RULES_NOTE}") >= 1 and "2 GB" not in t and not re.search(r"GPUs|numpy is available", t))
    ok("the one command that a helper runs as it stands is quoted too", "python3 '${RUN}/kit/step.py' '${RUN}' ${r}`" in (SKILL / "workflows/generate.js").read_text())
    ok("the instructions say it too", "kit/limited.sh" in (SKILL / "references/common.md").read_text() and "limited.sh" in (SKILL / "references/older-runs.md").read_text())


def part_text():
    """The instructions fit the scripts"""
    docs = {f.name: f.read_text() for f in SKILL.glob("references/*.md")}
    for f, t in docs.items():
        for script in set(re.findall(r"(?:kit|scripts)/([\w-]+\.(?:py|js|sh))", t)):
            ok(f"{f} names {script}", (SKILL / "scripts" / script).exists() or (SKILL / "workflows" / script).exists())
        for other in set(re.findall(r"`(?:SKILL/references/)?([\w-]+\.md)`", t)) & {"common.md", "deeper.md", "standard.md", "test.md", "lessons.md", "older-runs.md"}:
            ok(f"{f} points to {other}", other in docs)
    sys.path.insert(0, str(SKILL / "scripts"))
    import estimate
    rows, _ = estimate.table()
    wanted = {(s["row"], level) for kind, level in estimate.LEVEL.items() for s in estimate.steps(kind, 5)}
    missing = [w for w in wanted if w not in rows and w[0] not in ("scan", "look") and not w[0].startswith("own work")]
    ok("the table in lessons.md has every row the estimate needs", not missing, missing)
    ok("the blanks of the judge brief are the ten that collect.py fills", len(re.findall(r"<<.*?>>", docs["template-judge-brief.md"], re.S)) == 10)


def part_fetch():
    """Fetching IDEAgent, with pretend downloads: all of it or nothing, and never over a copy that is the user's"""
    home, stubs = TOP / "a home", TOP / "stubs"
    own, script = home / ".local/share/ideagent", SKILL / "scripts/new_run.py"
    for folder in (home, stubs):
        folder.mkdir(exist_ok=True)
    pin = re.search(r'PIN = "(\w+)"', script.read_text())[1]
    (stubs / "git").write_text(f"""#!/bin/sh
for last; do :; done
case "$*" in *" init "*) mkdir -p "$last/.git" ;; *checkout*) echo pretend-package > "$2/requirements.txt" ;; *rev-parse*) echo {pin} ;; *--ignored*) [ ! -e "$2/results" ] || echo '!! results/' ;; esac
""")
    (stubs / "uv").write_text(f"""#!/bin/sh
for last; do :; done
if [ "$1" = venv ]; then exec {shlex.quote(sys.executable)} -m venv --without-pip "$last"; fi
[ "$FAKE_NET" != down ] || {{ echo "no network" >&2; exit 2; }}
for d in "${{last%/*}}"/.venv/lib/python*/site-packages; do mkdir "$d/pretend_package-1.dist-info"; printf 'Name: pretend-package\\nVersion: 1\\n' > "$d/pretend_package-1.dist-info/METADATA"; done
""")
    for f in stubs.iterdir():
        f.chmod(0o755)
    env = {**ENV, "HOME": str(home), "PATH": f"{stubs}:{ENV['PATH']}"}
    env.pop("IDEAGENT_HOME", None)
    start = lambda fail=False, **more: sh(script, "fetch", "--topic", "t", "--kind", "deeper", "--base", BASE, fail=fail, env={**env, **more})
    package = lambda: next(own.glob(".venv/lib/python*/site-packages/pretend_package-1.dist-info"), None)
    ENV.pop("IDEAGENT_HOME", None)
    o = start(fail=True, FAKE_NET="down")
    ok("a download that breaks off is said and leaves nothing", "no network" in o and "could not be installed" in o and not own.exists(), o)
    o = start()
    mark = own / ".git/made-by-idea-skill"
    ok("the next try fetches it, with its mark", '"kind": "deeper"' in o and package() and mark.read_text() == "complete\n", o)
    ok("then it is used as it is", "Fetching" not in start())
    mark.write_text("unfinished\n")
    (own / "results").mkdir()  # a file that a killed try left behind
    ok("what a killed try left is noticed and fetched again", "Fetching" in start() and package() and mark.read_text() == "complete\n" and not (own / "results").exists())
    shutil.rmtree(package())
    ok("so is a copy that has lost a package", "Fetching" in start() and package())
    shutil.rmtree(package())
    (own / "results").mkdir()
    o = start(fail=True)
    ok("not over results of the user's own", "lacks some of its Python packages" in o and "left as it is" in o and (own / "results").exists(), o)
    (own / "results").rmdir()
    mark.unlink()
    o = start(fail=True)
    ok("nor over a copy that the user made", "left as it is" in o and (own / "requirements.txt").exists(), o)
    o = start(fail=True, IDEAGENT_HOME=str(home / "elsewhere"))
    ok("and nothing is written to a folder that the user named", "not there" in o and not (home / "elsewhere").exists(), o)


def part_install():
    """install.sh: first install, the same again, an update, and an uninstall that takes its own things only"""
    if not CHECKOUT:
        return print("      skipped: this is an installed copy")
    script = CHECKOUT / "install.sh"
    home, project = TOP / "home of somebody", TOP / "project of somebody"
    claude, share = home / ".claude", home / ".local/share"
    programs = ("pi", "opencode", "codex", "gemini", "copilot")
    path = ":".join(d for d in ENV["PATH"].split(":") if not any((Path(d) / p).exists() for p in programs))  # as if only Claude Code were here
    env = {**{k: v for k, v in ENV.items() if k != "CLAUDE_CONFIG_DIR"}, "HOME": str(home), "PATH": path}
    files = lambda: {str(f.relative_to(TOP)): f.read_bytes() for top in (home, project) for f in top.rglob("*") if f.is_file()}

    def run(*a, fail=False):
        p = subprocess.run(["sh", str(script), *a], capture_output=True, text=True, env=env, cwd=project)
        if (p.returncode != 0) != fail:
            ok(f"install.sh {' '.join(a)} ends as expected", False, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def clone(at, *more):
        (at / "ideagent").mkdir(parents=True)
        (at / "ideagent/code.py").write_text("x")
        (at / ".gitignore").write_text(".venv/\nresults/\n__pycache__/\n")
        for c in ("-c init.defaultBranch=main init -q", "add -A", "-c user.name=x -c user.email=x commit -qm x", "checkout -q --detach", "branch -qD main"):  # one commit and no branch, like the real one
            subprocess.run(["git", "-C", str(at), *c.split()], check=True, env=env)
        for f in (".venv/bin/python", "ideagent/__pycache__/x.pyc", *more):
            (at / f).parent.mkdir(parents=True, exist_ok=True)
            (at / f).write_text("x")
    # what is there already, and must be there in the end
    for f in (claude / "skills/idea/SKILL.md", claude / "skills/other/SKILL.md", claude / "agents/helper.md", claude / "settings.json", share / "idea/me.md", share / "idea/runs.jsonl", share / "other/x",
              project / "runs/one/x", project / "idea-runs/two/RESULTS.md", project / "me.md", project / "skill/x", project / "the/skill", project / "NOTICE"):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"somebody's {f.name}")
    before, stranger = files(), claude / "skills/idea"
    ok("an unknown option changes nothing", "unknown option" in run("--uninstal", fail=True) and files() == before)
    o = run("--uninstall")
    ok("uninstall without an installation takes nothing", "nothing of the skill is installed" in o and "left alone" in o and files() == before, o)
    run()
    shipped = lambda f: "__pycache__" not in f.parts and f.is_file()
    ok("the installed copy is this one, with the licence and the notice", {str(f.relative_to(stranger)) for f in stranger.rglob("*") if shipped(f)} == {str(f.relative_to(SKILL)) for f in SKILL.rglob("*") if shipped(f)} | {"LICENSE", "NOTICE"}
       and (stranger / "NOTICE").read_text() == (CHECKOUT / "NOTICE").read_text())
    retired = lambda: sorted(claude.glob("skills-retired/*"))
    ok("another skill of that name was moved, not deleted", len(retired()) == 1 and (retired()[0] / "SKILL.md").read_text() == "somebody's SKILL.md", retired())
    now = files()
    ok("the same again changes nothing", "already this version" in run() and files() == now)
    for changed in ("SKILL.md", "NOTICE"):
        (stranger / changed).open("a").write("changed\n")
        run()
    ok("an update moves the old version, also when only the notice differs", len(retired()) == 3 and files() == {**now, **{k: v for k, v in files().items() if "skills-retired" in k}}, retired())
    shutil.copy2(SKILL / "agents/idea-helper.md", claude / "agents/idea-helper.md")  # the first run does this
    git, agent = shutil.which("git"), share / "ideagent"
    if git:
        clone(agent, "results/x")
        (agent / ".git/made-by-idea-skill").write_text("complete\n")
        o = run("--uninstall")
        ok("IDEAgent with results of the user's own stays", "holds changes or files" in o and (agent / "results/x").exists(), o)
        shutil.rmtree(agent / "results")
        run()
    o = run("--uninstall")
    left = files()
    moved = {k.replace("/skills/idea/", f"/skills-retired/{retired()[0].name}/"): v for k, v in before.items()}
    ok("uninstall takes the skill, its old versions, the helper type and IDEAgent, and nothing else", left == moved and not agent.exists() and "skills/idea" in o, (sorted(set(left) ^ set(moved)), o))
    ok("  and says what it keeps", "kept: " in o and "left alone: " in o and "idea-runs/" in o, o)
    if git:
        clone(agent)
        ok("a copy of IDEAgent that the user made is not touched", run("--uninstall") and (agent / ".gitignore").exists())
        (agent / ".git/made-by-idea-skill").write_text("unfinished\n")
        (agent / "half").write_text("x")
        ok("one that the skill could not finish goes", "removed" in run("--uninstall") and not agent.exists())
    shared, now = home / ".agents/skills/idea", files()
    ok("nothing went into the shared folder, because no other program is here", not shared.exists())
    run("--for", "agents")
    ok("--for agents: only there", (shared / "SKILL.md").exists() and (stranger / "SKILL.md").read_text() == "somebody's SKILL.md" if stranger.exists() else (shared / "SKILL.md").exists())
    ok("uninstall finds it there, and leaves the rest", "skills/idea" in run("--uninstall") and files() == now and not shared.exists())
    (TOP / "bin/pi").write_text("#!/bin/sh\n")
    (TOP / "bin/pi").chmod(0o755)
    o = run()
    ok("with Claude Code and another program: in both places", (shared / "NOTICE").exists() and (stranger / "NOTICE").exists() and "/skill:idea" in o, o)
    run("--uninstall")
    (TOP / "bin/pi").unlink()
    ok("an unknown place is refused", "unknown option" in run("--for", "everybody", fail=True))


parts = {k[5:]: f for k, f in globals().copy().items() if k.startswith("part_") and k != "part_ask"}
words = [w for w in sys.argv[1:] if w != "--ask"]
try:
    if unknown := [w for w in words if not any(w in name for name in parts)]:
        sys.exit(f"There is no part called {', '.join(unknown)}. The parts: {', '.join(parts)}")
    for name, part in parts.items():
        if not words or any(w in name for w in words):
            print(f"\n== {name}: {part.__doc__}")
            no_runs()
            part()
    if "--ask" in sys.argv:
        print(f"\n== ask: {part_ask.__doc__}")
        part_ask()
finally:
    shutil.rmtree(TOP, ignore_errors=True)
print("\nFAILED: " + "; ".join(bad) if bad else "\nall passed")
sys.exit(bool(bad))
