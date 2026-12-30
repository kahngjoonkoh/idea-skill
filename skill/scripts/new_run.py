#!/usr/bin/env python3
"""Start an idea run: work out its size, make the run folder, copy the kit into it.

usage: new_run.py SLUG --topic "..." [--ideas N] [--kind standard|smaller|deeper|test|test-smaller|test-deeper]
                       [--have "..."] [--bulk MODEL] [--base DIR]        prints one JSON object

--topic   the topic in one or two sentences, or the user's idea in short. Helpers put it into search queries: no private detail
--ideas   how many ideas the user gets, 2 to 20; more drafts than that are written and filtered
--have    what is available to carry an idea out: people, hardware, data, time
--bulk    a cheaper model for searching and simple judging, when the session runs on a dearer one

The kit is copied so that later edits to the skill cannot disturb a run that is under way.
"""
import argparse, json, os, re, shutil, subprocess, sys
from datetime import date, datetime
from pathlib import Path

sys.dont_write_bytecode = True
from estimate import usage
from funnel import FEWEST, LEVEL, MOST, RULES, USUAL, mine, plan, rules
from harness import harness

PIN = "86ff58ff9065600f4bd81eb415a1b3565130b11b"  # driver.py relies on this version's internals
URL = "https://github.com/declare-lab/IDEAgent.git"
SKILL = Path(__file__).resolve().parent.parent
named = re.match(r"`([^`]+)`|(\S+)", mine("IDEAgent"))  # a folder with spaces goes in backticks; what follows it is a remark
OWN = Path("~/.local/share/ideagent").expanduser()  # the skill fetches IDEAgent into this folder and no other
MADE = ".git/made-by-idea-skill"  # the mark in that copy: "unfinished", then "complete". Without it a copy is never deleted, neither here nor by install.sh --uninstall
IDEAGENT = Path(os.environ.get("IDEAGENT_HOME") or named and (named[1] or named[2]) or OWN).expanduser()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser()


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True).stdout.strip()


def unfinished(folder: Path) -> bool:
    return (folder / MADE).exists() and "unfinished" in (folder / MADE).read_text()


def problem(folder: Path) -> str:
    if not folder.exists():
        return "not there"
    if unfinished(folder):
        return "only half installed"
    if git(folder, "rev-parse", "HEAD") != PIN:
        return f"not at version {PIN[:7]}"
    if git(folder, "status", "--porcelain", "--untracked-files=no"):
        return "has local changes"
    if not (folder / ".venv/bin/python").exists():
        return "has no .venv"
    whole = "import sys; from importlib.metadata import version; [version(p) for p in open(sys.argv[1]).read().split()]"
    if subprocess.run([str(folder / ".venv/bin/python"), "-B", "-c", whole, str(folder / "requirements.txt")], capture_output=True).returncode:
        return "lacks some of its Python packages"
    return ""


def replaceable(folder: Path) -> bool:
    """Whether this is the copy that install() made, with nothing else in it: no edits, no results of somebody's own runs"""
    if folder.is_symlink() or not (folder / MADE).exists():
        return False
    p = subprocess.run(["git", "-C", str(folder), "status", "--porcelain", "--untracked-files=normal", "--ignored"], capture_output=True, text=True)
    own = git(folder, "for-each-ref") or git(folder, "rev-list", "--skip=1", "--max-count=1", "HEAD")  # the skill's copy has one commit and no branch; more than that, or a stash, is the user's work
    return unfinished(folder) or p.returncode == 0 and not own and all(re.fullmatch(r"!! (\.venv/|.*__pycache__/)", l) for l in p.stdout.splitlines())


def install(folder: Path):
    if folder != OWN:
        sys.exit(f"IDEAgent at {folder}: {problem(folder)}. IDEAGENT_HOME or me.md names this folder, so it is left as it is. Mend it, or take its name out there; then the skill fetches a copy of its own.")
    if folder.exists() and not replaceable(folder):
        sys.exit(f"IDEAgent at {folder}: {problem(folder)}. It was not fetched by the skill, or something was changed or added since, so it is left as it is. Mend it or move it away, and start the run again.")
    print(f"Fetching IDEAgent from {URL} into {folder} (about 420 MB with its Python packages, 570 MB without uv)", file=sys.stderr)
    run = lambda *c: subprocess.run([str(x) for x in c], check=True, stdout=sys.stderr)
    shutil.rmtree(folder, ignore_errors=True)  # an earlier try that broke off, or another version
    folder.parent.mkdir(parents=True, exist_ok=True)
    try:
        run("git", "-c", "init.defaultBranch=main", "init", "--quiet", folder)
        (folder / MADE).write_text("unfinished\n")  # first of all, so that a try that is killed is known for what it is
        run("git", "-C", folder, "fetch", "--quiet", "--depth", "1", URL, PIN)
        run("git", "-C", folder, "checkout", "--quiet", PIN)
        if shutil.which("uv"):
            run("uv", "venv", "--quiet", "--python", "3.12", folder / ".venv")
            run("uv", "pip", "install", "--quiet", "--python", folder / ".venv/bin/python", "-r", folder / "requirements.txt")
        else:
            run(sys.executable, "-m", "venv", folder / ".venv")
            run(folder / ".venv/bin/python", "-m", "pip", "install", "--quiet", "-r", folder / "requirements.txt")
        (folder / MADE).write_text("complete\n")
    except (OSError, subprocess.CalledProcessError) as e:
        shutil.rmtree(folder, ignore_errors=True)
        sys.exit(f"IDEAgent could not be installed: {e}\nNothing of it is left in {folder}. Mend that and start the run again.")


def install_helper() -> bool:
    """The light helper type lives in ~/.claude/agents. Sessions that are open pick it up within seconds. Elsewhere workflow.mjs knows what it stands for."""
    if harness() != "claude":
        return True
    ours, there = SKILL / "agents/idea-helper.md", CLAUDE / "agents/idea-helper.md"
    try:
        if there.exists() and "for the /idea skill" not in there.read_text(errors="replace"):  # install.sh --uninstall goes by the same words
            print(f"light helper not installed ({there} is somebody else's and stays); the ordinary one is used", file=sys.stderr)
            return False
        if not there.exists() or there.read_text() != ours.read_text():
            there.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ours, there)
        return True
    except OSError as e:
        print(f"light helper not installed ({e}); the ordinary one is used", file=sys.stderr)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--topic", required=True)
    ap.add_argument("--ideas", type=int, default=USUAL)
    ap.add_argument("--kind", choices=list(LEVEL), default="standard")
    ap.add_argument("--have", default="")
    ap.add_argument("--bulk", default="")
    ap.add_argument("--base", help="folder that holds idea runs (default: ./runs if it exists, else ./idea-runs)")
    a = ap.parse_args()
    if not FEWEST <= a.ideas <= MOST:
        sys.exit(f"a run gives {FEWEST} to {MOST} ideas")
    mode, tool = {"smaller": "standard"}.get(a.kind, a.kind.split("-")[0]), None
    if mode == "deeper":  # the other kinds do not use IDEAgent
        tool = IDEAGENT
        if problem(tool):
            install(tool)
            if problem(tool):
                sys.exit(f"IDEAgent at {tool}: {problem(tool)}")
    slug = re.sub(r"[^a-z0-9]+", "-", a.slug.lower()).strip("-")[:40] or "ideas"
    base = Path(a.base).expanduser() if a.base else (Path("runs") if Path("runs").is_dir() else Path("idea-runs"))
    name, n = f"{slug}-{date.today()}", 1
    while (base / name).exists():
        n += 1
        name = f"{slug}-{date.today()}-{n}"
    run = (base / name).resolve()
    (run / "kit").mkdir(parents=True)
    for f in [*SKILL.glob("scripts/*"), *SKILL.glob("workflows/*.js"), *SKILL.glob("references/*.md")]:
        if f.is_file() and not f.name.startswith("selftest"):
            shutil.copy2(f, run / "kit" / f.name)
    (run / ".gitignore").write_text("*\n")  # the briefs hold private context; keep the run out of commits
    for f in {"deeper": ("brief.md", "judge-brief.md"), "test": ("judge-brief.md",)}.get(mode, ()):  # collect.py fills in a standard run's
        shutil.copy2(SKILL / "references" / f"template-{f}", run / f)
    common = {"run": str(run), "effort": LEVEL[a.kind], **({"helper": "idea-helper"} if install_helper() else {}), **({"bulk": a.bulk} if a.bulk else {}), **({"rules": rules()} if rules() != RULES else {})}
    info = {"slug": slug, "topic": a.topic, "have": a.have, "created": str(date.today()), "started": datetime.now().astimezone().isoformat(timespec="seconds"),
            "harness": harness(), "mode": mode, **plan(a.kind, a.ideas), "effort": LEVEL[a.kind], "common": common, "week_before": usage()}
    if tool:
        info |= {"tool": str(tool), "pin": PIN}
    (run / "run.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
    print(json.dumps({"run": str(run), "kind": a.kind, "gives": info["want"], "drafts": info["ideas"]}, indent=1))


if __name__ == "__main__":
    main()
