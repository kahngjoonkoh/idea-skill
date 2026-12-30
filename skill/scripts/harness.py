#!/usr/bin/env python3
"""Say which agent program (harness) this session runs in, and how its helpers are to be started.

usage: harness.py     prints one JSON object: name, command, model, at_once

name       claude, or one of the programs that workflow.mjs can start; custom: the user's own command; empty: not recognised
IDEA_HARNESS=NAME in front of a command names the program by hand. Three lines in ~/.local/share/idea/me.md are read here, for every program but Claude Code:
  Helper command: ...    a command that reads a request on stdin and prints the answer, for programs that are not on the list
  Helper model: ...      the model the helpers use, in the words of the program
  Helpers at once: 2     how many work side by side (4 if nothing is said)
"""
import json, os, re, subprocess, sys
from functools import cache
from pathlib import Path

sys.dont_write_bytecode = True
from funnel import mine

PROGRAMS = ("claude", "pi", "opencode", "codex", "gemini", "copilot")
MARKS = {"PI_CODING_AGENT": "pi", "OPENCODE": "opencode", "CLAUDECODE": "claude"}  # set in the shells they start; the first two may inherit the third
AT_ONCE = 4


def program(args: str) -> str:
    """The agent program behind a command line, also when node or bun runs it"""
    words = args.split()
    if words and re.fullmatch(r"(node|nodejs|bun|deno|python[\d.]*)", os.path.basename(words[0])):
        words = [w for w in words[1:] if not w.startswith("-")]
    name = re.sub(r"\.(js|mjs|cjs|exe)$", "", os.path.basename(words[0])) if words else ""
    return name if name in PROGRAMS else ""


def parents() -> str:
    """The nearest agent program above this process"""
    try:
        text = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,args="], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    above = {int(m[1]): (int(m[2]), m[3]) for m in re.finditer(r"^\s*(\d+)\s+(\d+)\s+(.*)$", text, re.M)}
    pid = os.getppid()
    for _ in range(40):
        if pid not in above:
            return ""
        pid, args = above[pid]
        if found := program(args):
            return found
    return ""


@cache
def harness() -> str:
    name = os.environ.get("IDEA_HARNESS", "").strip().lower() or parents() or next((n for mark, n in MARKS.items() if os.environ.get(mark)), "")
    return name if name == "claude" or not mine("Helper command") else "custom"


def at_once() -> int:
    if harness() == "claude":
        return 16  # what one workflow of Claude Code allows
    said = re.match(r"\d+", mine("Helpers at once"))
    return max(1, int(said[0])) if said else AT_ONCE


def model() -> str:
    """The helpers' model. Pi tells its shells the model of the session; elsewhere empty stands for the program's usual one."""
    if said := mine("Helper model"):
        return said.strip("`")
    here = [os.environ.get(k, "") for k in ("PI_PROVIDER", "PI_MODEL")]
    return "/".join(here) if harness() == "pi" and all(here) else ""


if __name__ == "__main__":
    print(json.dumps({"name": harness(), "command": mine("Helper command").strip("`"), "model": model(), "at_once": at_once()}))
