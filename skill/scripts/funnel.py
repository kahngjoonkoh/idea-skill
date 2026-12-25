#!/usr/bin/env python3
"""How big each kind of run is, and where a standard run stands. The other scripts import this; it prints nothing.

A standard run is a funnel with the cheapest filter first. For N ideas, 2N drafts are written and each gets one quick
check. The best N + 2 get a second check by another helper and a short test, three scorers put what is left in order,
and the user gets the best N. As soon as fewer than N are left, one top-up round writes twice the missing number.
Whatever is missing after that stays missing. A smaller run is the same funnel for half as many ideas, stopped after the
quick check: fewer ideas alone would hardly be faster, because the slowest helper of a step sets the time.
"""
import json, os, re
from pathlib import Path

HOME = Path(os.environ.get("IDEA_INDEX") or "~/.local/share/idea").expanduser()  # the index of all runs, and me.md
# What every helper is told instead of the project's own notes. The same line is the default in each workflow.
RULES = "no commits, no pushes, no GPU work, leave running services alone, change and download nothing outside the run folder"

FEWEST, MOST, USUAL = 2, 20, 5
# Two medium checks by different helpers find as much as one at xhigh for the same price (lessons.md), so medium is the
# level of a standard run and of a test. The deeper kinds keep the xhigh of the long pipeline.
LEVEL = {"standard": "medium", "smaller": "medium", "deeper": "xhigh", "test": "medium", "test-smaller": "medium", "test-deeper": "xhigh"}


def read(f: Path, other=None):
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return other


def mine(what: str) -> str:
    """One of the two lines of ~/.local/share/idea/me.md that scripts read, `IDEAgent: FOLDER` and `Rules for helpers: ...`; the rest of it is for the model"""
    f = HOME / "me.md"
    m = re.search(rf"^[-*\s]*{re.escape(what)}\s*:[ \t]*(\S.*)$", f.read_text(), re.M | re.I) if f.exists() else None
    return m[1].strip("* ") if m else ""


def rules() -> str:
    return f"{RULES}, {mine('Rules for helpers').rstrip('.')}" if mine("Rules for helpers") else RULES


def plan(kind: str, want: int = USUAL) -> dict:
    """want: what the user gets. ideas: how many drafts are written for it, and split: by whom. checks: how often each is checked."""
    checks = 1 if kind.endswith("smaller") else 2
    if kind.startswith("test"):
        return {"want": 1, "ideas": 1, "split": {}, "checks": checks}
    drafts = max(12, 2 * want) if kind == "deeper" else 2 * want  # the long pipeline was measured with 12
    plain = 2 if drafts >= 8 else 1  # a plain prompt for comparison
    fresh = (drafts - plain) // 2 if kind == "deeper" else drafts - plain
    split = {"ideagent": drafts - plain - fresh} if kind == "deeper" else {}
    return {"want": want, "ideas": drafts, "split": {**split, "fresh": fresh, "plain": plain}, "checks": checks}


def kind_of(info: dict) -> str:
    """The kind a run.json stands for. Older runs are called quick, normal, deep and test."""
    mode, once = info["mode"], info.get("checks") == 1
    if mode == "standard":
        return "smaller" if once else mode
    if mode == "test" and "checks" in info:
        return "test-smaller" if once else "test-deeper" if info["effort"] == LEVEL["test-deeper"] else mode
    return mode


def looks(drafts: int) -> int:
    """Helpers that look around before anybody writes: more drafts need more to start from."""
    return 2 if drafts <= 10 else 3 if drafts <= 20 else 4


def name(card: int) -> str:
    return f"D{card:02d}"


def state(run: Path) -> dict:
    """Which drafts of a standard run are where, worked out from quick.json, blind-numbers.json and second.json alone."""
    info = read(run / "run.json")
    want, once = info["want"], info["checks"] == 1
    rounds = read(run / "quick.json", {"rounds": []})["rounds"]
    order = [name(c) for r in rounds for c in r["order"]]  # passed the quick check, best first, repeats left out
    number = read(run / "blind-numbers.json", {})
    stands = {number.get(c["id"]): c["stands"] != "falls" for c in read(run / "second.json", {"checks": []})["checks"]}
    standing = [d for d in order if stands.get(d)]
    waiting = [d for d in order if d not in stands]
    left = len(standing) + len(waiting)
    tries = sum(c["step"] == "quick" and c.get("top_up", False) for c in costs(run))
    short = max(0, want - left) if len(rounds) == 1 and tries < 2 else 0
    # N + 2 go to the second check. After it, more go only if fewer than N stand.
    room = want + 2 - len(standing) if len(standing) < want and not once else 0
    return {"rounds": len(rounds), "order": order, "stands": stands, "standing": standing, "waiting": waiting,
            "top_up": 2 * short, "next": [] if short else waiting[:room]}


def costs(run: Path) -> list[dict]:
    f = run / "costs.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
