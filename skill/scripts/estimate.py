#!/usr/bin/env python3
"""Work out how long a run takes and what share of the week it uses, and word the question that is asked before it starts.

usage: estimate.py [N] --topic "..."  [--bulk MODEL]     N ideas on a topic (5 if left out)
       estimate.py --test "..."  [--bulk MODEL]          testing the user's own idea

Prints one JSON object: `ask` goes to AskUserQuestion as it is, `start_with` holds the new_run.py options for each answer, `basis` says what the
numbers rest on. --bulk: the session runs on a model about twice as dear, and searching and simple judging go to MODEL (see SKILL.md).

Outside Claude Code there is no weekly meter: the price is then given in tokens, and only runs of the same agent program are learned from.

Where the numbers come from: the table in lessons.md (minutes and price of single helpers) and the step times in RUN/costs.jsonl of the finished
runs in the index. Helpers of a step work side by side, so the step takes as long as the slowest: the time is drawn many times over from the
measured minutes, each draw stretched or shortened a little because few helpers have been timed, and the range is where most draws land.
The share was measured on the Ultra plan and is scaled to the plan this machine is signed in with.
"""
import argparse, json, math, os, random, re, subprocess, sys
from datetime import datetime
from functools import cache
from pathlib import Path

sys.dont_write_bytecode = True
from funnel import FEWEST, HOME, LEVEL, MOST, USUAL, costs, kind_of, looks, plan, read
from harness import at_once, harness

HERE = Path(__file__).resolve().parent
LESSONS = next((f for f in (HERE.parent / "references/lessons.md", HERE / "lessons.md") if f.exists()), None)
INDEX = HOME / "runs.jsonl"
WEEK = {"pro": 1, "max": 5, "ultra": 10}  # each plan's weekly usage as a multiple of Pro's: claude.com/pricing, 26 December 2026
MEASURED_ON = "ultra"  # the plan behind the price of 1% of the week in lessons.md
LADDER = ["low", "medium", "high", "xhigh", "max"]
ENOUGH = 5   # helpers of one kind that have to be timed before the table no longer counts
# Which row of the table a phase of a workflow belongs to; None stands for the workflow as a whole
ROWS = {("quick", "Look around"): "look", ("quick", "Directions"): "directions", ("quick", "Write"): "writer", ("quick", "Check"): "quick check", ("quick", "Choose"): "chooser",
        ("second", "Second check"): "second check", ("scores", "Score"): "scorer", ("checks", "Check"): "first check", ("scan", "Scan"): "scan",
        ("fresh", None): "fresh writers", ("generate", None): "IDEAgent draft"}
up = lambda n, d: -(-n // d)


# ------------------------------------------------------------------ the plan's weekly meter

def claude(*words: str) -> str:
    """What the claude command answers; these two questions cost nothing. Empty if it cannot be asked."""
    try:
        return subprocess.run(["claude", *words], cwd="/tmp", stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=float(os.environ.get("IDEA_USAGE_TIMEOUT") or 45)).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


@cache
def subscription() -> str:
    """The plan: pro, max or ultra. "api" means paying per token, and every other agent program. Empty if it cannot be read, or if nobody publishes how much a week of it holds (Team, Enterprise)."""
    if harness() != "claude":
        return "api"
    try:
        d = json.loads(claude("auth", "status"))
    except ValueError:
        return ""
    name = f"{d.get('subscriptionType') or ''} {d.get('planTier') or ''}".lower()
    if not name.strip():  # a sign-in by token belongs to a plan too, but does not say to which
        return "api" if d.get("authMethod") == "api_key" or d.get("apiProvider") not in (None, "firstParty") else ""
    if re.search(r"team|enterprise", name):
        return ""
    return "ultra" if re.search(r"20x|ultra", name) else "max" if re.search(r"5x|max", name) else "pro" if "pro" in name else ""  # Ultra was called Max 20x


def usage() -> dict | None:
    """{"used": 12, "resets": "Jan 5, 4pm"} from `claude -p "/usage"`; None if it cannot be read. `model`: a separate meter for one model."""
    if harness() != "claude":
        return None
    text = claude("-p", "/usage", "--no-session-persistence")  # or Claude Code would keep the whole printout as a chat
    lines, found = text.splitlines(), []
    for i, line in enumerate(lines):
        if not re.search(r"\bweek", line, re.I):
            continue
        near = [line]  # the number may stand on one of the next two lines
        for later in lines[i + 1:i + 3]:
            if not later.strip() or re.search(r"\b(week|session)", later, re.I):
                break
            near.append(later)
        near = " · ".join(near)
        number = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", near, re.I)
        if not number or float(number[1]) > 100:
            continue
        used = float(number[1])
        if re.search(r"\b(left|remaining|available)\b", near, re.I):
            used = 100 - used
        resets = re.search(r"\bresets?:?\s+(?:on |at )?([^(·|\n]+)", near, re.I)
        found.append((line.lower(), {"used": round(used), "resets": resets[1].strip() if resets else ""}))
    if not found:
        return None
    everything = next((f for f in found if "all models" in f[0]), found[0])
    single = next((f[1]["used"] for f in found if f is not everything and "(" in f[0]), None)
    return everything[1] | ({"model": single} if single is not None else {})


# ------------------------------------------------------------------ what helpers took

@cache
def table() -> tuple[dict, tuple[float, float]]:
    """{(helper, level): (minutes, thousand tokens, price in million)} and the price of 1% of the week, from lessons.md"""
    rows, text = {}, LESSONS.read_text() if LESSONS else ""
    for m in re.finditer(r"^\| *([^|]+?) *\| *(\w+) *\| *([\d. ]+?) *\| *([\d.]+) *\| *([\d.]+) *\|", text, re.M):
        rows[m[1], m[2]] = ([float(x) for x in m[3].split()], float(m[4]), float(m[5]))
    point = re.search(r"1% of the week is ([\d.]+) to ([\d.]+) million", text)
    if not rows or not point:
        sys.exit("the table in lessons.md cannot be read, so there is no estimate: ask without numbers, and mend the table")
    return rows, (float(point[1]), float(point[2]))


def nearest(row: str, level: str) -> str:
    """The level whose numbers the table lends: this one, or the closest one that was measured"""
    return min((l for r, l in table()[0] if r == row), key=lambda l: abs(LADDER.index(l) - LADDER.index(level)))


@cache
def finished() -> list[tuple[dict, list[dict]]]:
    """(run.json, costs.jsonl) of every finished run whose steps were timed"""
    index = [json.loads(l) for l in INDEX.read_text().splitlines() if l.strip()] if INDEX.exists() else []
    some = [(read(Path(r["run"]) / "run.json", {}), costs(Path(r["run"]))) for r in index]
    return [(i, c) for i, c in some if i.get("effort") and i.get("harness", "claude") == harness() and any(x["step"] == "whole run" for x in c)]


def span(x: dict) -> float:
    return (datetime.fromisoformat(x["end"]) - datetime.fromisoformat(x["start"])).total_seconds() / 60


def own_work(lines: list[dict]) -> float:
    """Minutes of a finished run in which no helper worked. A gap of more than 45 minutes was a pause, not work."""
    whole = next(x for x in lines if x["step"] == "whole run")
    busy = sorted((datetime.fromisoformat(x["start"]), datetime.fromisoformat(x["end"])) for x in lines if x.get("start") and x["step"] != "whole run")
    at, total = datetime.fromisoformat(whole["start"]), 0
    for start, end in [*busy, (datetime.fromisoformat(whole["end"]),) * 2]:
        gap = (start - at).total_seconds() / 60
        total += gap if 0 < gap <= 45 else 0
        at = max(at, end)
    return total


def timed(info: dict, lines: list[dict]):
    """(row, minutes, thousand tokens each) for every group of helpers in a finished run"""
    for x in lines:
        if not x.get("start") or x.get("ended") == "FAILED":
            continue
        for phase, p in x.get("phases", {}).items():
            if (x["step"], phase) in ROWS and p["minutes"]:
                yield ROWS[x["step"], phase], p["minutes"], p["tokens"] / 1000 / len(p["minutes"])
        if (x["step"], None) in ROWS:
            pieces = info["split"].get("ideagent") or 1 if x["step"] == "generate" else 1
            yield ROWS[x["step"], None], [span(x) / pieces], (x.get("tokens") or 0) / 1000 / pieces


@cache
def measured(row: str, level: str) -> tuple[list[float], list[float]]:
    """Minutes and thousand tokens of the helpers of one kind, from finished runs"""
    minutes, tokens = [], []
    for info, lines in finished():
        if info["effort"] != level and row not in ("scan", "look"):  # those two work at medium in every run
            continue
        if row == f"own work, {kind_of(info).removesuffix('-smaller').removesuffix('-deeper')}":
            minutes.append(own_work(lines) / max(1, info["want"] / 10))
        more = more_to_read(info["want"] + 2, level) if row == "scorer" else 1
        for this, took, each in timed(info, lines):
            if this == row:
                minutes += [m / more for m in took]
                tokens += [each / more] * len(took)
    return minutes, tokens


@cache
def helper(row: str, level: str) -> tuple[list[float], float]:
    """Minutes to draw from, and the price of one helper"""
    minutes, tokens, price = table()[0][row, nearest(row, level)]
    seen, sizes = measured(row, level)
    if tokens and len(sizes) >= ENOUGH:
        price *= sum(sizes) / len(sizes) / tokens
    return (seen if len(seen) >= ENOUGH else minutes + seen), price


# ------------------------------------------------------------------ what a run consists of

def step(row: str, helpers: int = 1, in_a_row: bool = False, size: float = 1, beside: bool = False) -> dict:
    """size: how much bigger than usual one helper's share is. beside: runs next to a longer step, so it adds no time."""
    return {"row": row, "helpers": helpers, "in_a_row": in_a_row, "size": size, "beside": beside}


def rounds(drafts: int, look: bool = True) -> list[dict]:
    return [step("look", looks(drafts))] * look + [step("directions"), step("writer", drafts), step("quick check", up(drafts, 3)), step("chooser")]


more_to_read = lambda ideas, level: max(1, ideas / (4 if nearest("scorer", level) == "medium" else 8))  # the scorers in the table read four ideas each at medium, eight at the other levels
second = lambda ideas: step("second check", up(ideas, 2))
scoring = lambda ideas, level: step("scorer", 3, size=more_to_read(ideas, level))
own = lambda kind, want=1, part=1: step(f"own work, {kind}", size=max(1, want / 10) * part)


def steps(kind: str, want: int) -> list[dict]:
    p = plan(kind, want)
    if kind == "smaller":
        return [*rounds(p["ideas"]), own(kind, want)]
    if kind == "standard":
        go_on = min(want + 2, p["ideas"])
        return [*rounds(p["ideas"]), second(go_on), scoring(go_on, LEVEL[kind]), own(kind, want)]
    if kind == "deeper":
        left = round(0.7 * p["ideas"])  # 8 of 10 and 8 of 12 were left after the first check
        return [step("scan", 8), step("IDEAgent draft", p["split"]["ideagent"], in_a_row=True), step("fresh writers", size=max(1, p["split"]["fresh"] / 5), beside=True),
                step("first check", up(p["ideas"], 2)), second(left), scoring(left, LEVEL[kind]), own(kind, want)]
    return [step("first check"), *[second(1)] * (p["checks"] - 1), own("test")]


def in_time_with(draws: list[float], side: int) -> float:
    """How long helpers take of whom only so many work side by side: whoever is free takes the next one"""
    ends = [0.0] * side
    for d in draws:
        ends[ends.index(min(ends))] += d
    return max(ends)


def minutes(some: list[dict], level: str) -> tuple[float, float]:
    dice, totals, side = random.Random(1), [], at_once()
    for _ in range(3000):
        total = 0
        for s in some:
            pool, _ = helper(s["row"], level)
            draws = [dice.choice(pool) * math.exp(dice.gauss(0, 0.25)) for _ in range(s["helpers"])]
            time = sum(draws) if s["in_a_row"] else in_time_with(draws, side)
            total += 0 if s["beside"] else time * s["size"]
        totals.append(total)
    totals.sort()
    return totals[600], totals[2550]  # seven draws in ten land in between; one in five is faster


def price(some: list[dict], level: str, bulk: str = "") -> float:
    """In million fresh input tokens: what the helpers read and write, weighted by what it costs"""
    return sum(helper(s["row"], level)[1] * s["helpers"] * s["size"] for s in some) * (2 if bulk else 1)


def percent(some: list[dict], level: str, bulk: str = "", plan_name: str = "") -> tuple[float, float] | None:
    """The share of a week, from and to; None if the plan's week is not known"""
    point = point_price() if not plan_name else table()[1]
    return (0.85 * price(some, level, bulk) / point[1], 1.15 * price(some, level, bulk) / point[0]) if point else None


@cache
def point_price() -> tuple[float, float] | None:
    """The price of 1% of this plan's week. If the meter moved less during finished runs than their price says, the limit must be larger than the table thinks."""
    name, spent, moved, runs = subscription(), 0, 0, 0
    for info, lines in finished():
        before, after = info.get("week_before"), next(x for x in lines if x["step"] == "whole run").get("week_after")
        if not before or not after or before["resets"] != after["resets"] or after["used"] < before["used"]:
            continue
        spent += sum(helper(row, info["effort"])[1] * len(took) * (info["split"]["ideagent"] if row == "IDEAgent draft" else 1) for row, took, _ in timed(info, lines))
        moved, runs = moved + after["used"] - before["used"], runs + 1
    least = spent / (moved + 1)  # whole percents only, and other sessions move the meter too, so 1% is worth at least this
    if name not in WEEK:  # then only the meter can tell
        return (least, spent / (moved - 1)) if moved >= 3 else None
    low, high = (p * WEEK[name] / WEEK[MEASURED_ON] for p in table()[1])
    return (max(low, least), max(high, least)) if runs >= 3 else (low, high)


# ------------------------------------------------------------------ plain words

def in_time(low: float, high: float) -> str:
    if high < 92:
        grid = 5 if high < 40 else 10
        a, b = (max(grid, grid * round(m / grid)) for m in (low, high))
        return f"about {b} minutes" if a == b else f"{a} to {b} minutes"
    a, b = math.floor((low + 8) / 30), math.ceil((high - 8) / 30)  # half hours, outwards unless it is a matter of minutes
    return f"about {b / 2:g} hours" if a >= b else f"{max(a, 1) / 2:g} to {b / 2:g} hours"


def in_share(low: float, high: float) -> str:
    middle, grid = math.sqrt(low * high), 0.5 if high < 3.25 else 1 if high < 20 else 5
    if high < 1.6:
        return "about 1%" if middle >= 0.85 else f"about {max(0.1, round(middle, 1)):g}%"
    return f"{grid * round(low / grid):g} to {grid * round(high / grid):g}%"


def share(some: list[dict], level: str, bulk: str = "", of: str = "the week") -> str:
    """The share of the week in words, or the nearest thing to it that can be said about this plan"""
    if subscription() == "api":
        return f"about as much as {max(1, round(price(some, level, bulk)))} million fresh input tokens"
    known = percent(some, level, bulk)
    return f"{in_share(*known)} of {of}" if known else f"a share of {of} that is not known for this plan (on Ultra, {in_share(*percent(some, level, bulk, MEASURED_ON))})"


def say(some: list[dict], level: str, bulk: str = "") -> str:
    return f"{in_time(*minutes(some, level))}, {share(some, level, bulk)}"


# ------------------------------------------------------------------ the question

def question(want: int, topic: str, test: bool, bulk: str) -> dict:
    few = max(FEWEST, up(want, 2))
    kinds = (("test", 1), ("test-deeper", 1), ("test-smaller", 1)) if test else (("standard", want), ("deeper", want), ("smaller", few))
    what = [s[0].upper() + s[1:] for s in (say(steps(k, n), LEVEL[k], bulk) for k, n in kinds)]
    main, week = kinds[0][0], usage() if subscription() != "api" else None
    takes = f"{in_time(*minutes(steps(*kinds[0]), LEVEL[main]))} and {share(steps(*kinds[0]), LEVEL[main], bulk, 'your weekly limit')}"
    ran = sum(kind_of(i) == main for i, _ in finished())
    before = f"Going by {ran} earlier run{'s' * (ran > 1)}" if ran else "Estimate"
    used = f" {week['used']}% of the week is used so far" + (f"; it starts again {week['resets']}" if week["resets"] else "") + "." if week else "" if subscription() == "api" else " How much of the week is already used could not be read."
    if harness() != "claude" and not ran:
        used += " These figures were measured with Claude; another model can take much longer or shorter, and the first run here will show it."
    if week and week["used"] + (percent(steps(*kinds[0]), LEVEL[main], bulk) or (0, 0))[1] > 100:
        used += " This run may not fit into what is left."
    if bulk and subscription() != "api":
        used += " On this model it also draws on the model's own weekly limit" + (f" ({week['model']}% used)" if week and "model" in week else "") + "."
    topic = topic.strip().rstrip("?.!")
    if test:
        asks = f"Test your idea “{topic}”? Two separate helpers try to break it: they look for work that already answers it and for loopholes, and run a short test. You hear whether it holds. {before}: {takes}.{used}"
        options = [("Start (Recommended)", f"Two checks and a short test. {what[0]}.", "--kind test"),
                   ("Deeper, slower check", f"The same two helpers think much longer. {what[1]}.", "--kind test-deeper"),
                   ("Smaller, faster check", f"One helper only. {what[2]}.", "--kind test-smaller")]
    else:
        drafts, long = plan("standard", want)["ideas"], plan("deeper", want)["ideas"]
        asks = (f"Look for {want} research ideas on “{topic}”? Helpers write {drafts} drafts and try to knock each one down. Up to {min(want + 2, drafts)} of them then get a second check and a short test, "
                f"and you get the best {want} in order. {before}: {takes}.{used} For another number of ideas, go to the last line and type it there.")
        options = [("Start (Recommended)", f"{want} ideas from {drafts} drafts, checked twice and tested. {what[0]}.", f"--ideas {want}"),
                   ("Deeper, slower run", f"{want} ideas from {long} drafts: a wider paper search, a third kind of writer, longer checks. {what[1]}.", f"--kind deeper --ideas {want}"),
                   ("Smaller, faster run", f"{few} ideas from {2 * few} drafts, checked only once: leads to look into. {what[2]}.", f"--kind smaller --ideas {few}")]
    options.append(("Don't start", "Nothing runs.", ""))
    timed = sum(len(measured(s["row"], LEVEL[main])[0]) for s in steps(*kinds[0]))
    return {"ask": {"questions": [{"question": asks, "header": "Idea run", "multiSelect": False, "options": [{"label": l, "description": d} for l, d, _ in options]}]},
            "start_with": {l: a + (f" --bulk {bulk}" if bulk else "") for l, _, a in options if a},
            "basis": f"{ran} finished run(s) of this kind, {timed} timed helpers; the rest from the table in lessons.md. Plan: {subscription() or 'unknown'}. Weekly meter: {week or 'not read'}. Agent program: {harness() or 'not recognised'}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("want", nargs="?", type=int, default=USUAL)
    ap.add_argument("--topic", default="")
    ap.add_argument("--test", default="")
    ap.add_argument("--bulk", default="")
    a = ap.parse_args()
    if not a.topic and not a.test:
        ap.error("say what the run is about: --topic or --test")
    want = min(MOST, max(FEWEST, a.want))
    out = question(want, a.test or a.topic, bool(a.test), a.bulk)
    if want != a.want and not a.test:
        out["say_first"] = f"A run gives {FEWEST} to {MOST} ideas, so this asks about {want} instead of {a.want}."
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
