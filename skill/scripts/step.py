#!/usr/bin/env python3
"""Run IDEAgent one pass and lay out the model calls it is waiting for.

usage: step.py RUN ROUND        prints one line of JSON

Each waiting call becomes RUN/gen/asks/rNNN-K.md, which names the file its answer goes in.
"""
import json, os, re, subprocess, sys
from pathlib import Path

run, rnd = Path(sys.argv[1]).resolve(), int(sys.argv[2])
gen, info = run / "gen", json.loads((run / "run.json").read_text())
tool = Path(info["tool"])
env = {k: v for k, v in os.environ.items() if not k.endswith(("_API_KEY", "_AUTH_TOKEN"))}  # no model is called from here
env["PYTHONDONTWRITEBYTECODE"] = "1"
head = subprocess.run(["git", "-C", str(tool), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
if head != info["pin"]:
    print(json.dumps({"status": "ERROR", "round": rnd, "of": info["drafts"], "n": 0, "stages": [], "drafts": -1,
                      "note": f"IDEAgent at {tool} is not at version {info['pin'][:7]}"}))
    sys.exit()
p = subprocess.run([str(tool / ".venv/bin/python"), str(Path(__file__).with_name("driver.py")),
                    str(gen / "config.yaml"), str(gen), str(tool)], capture_output=True, text=True, env=env, cwd=gen)
out = p.stdout.strip()
waiting = json.loads((gen / "pending.json").read_text()) if (gen / "pending.json").exists() else []
why = {}
if p.returncode == 3:
    status = "BAD"
    for line in out.splitlines()[1:]:
        cid, _, reason = line.partition(": ")
        why[cid.strip()] = reason.strip()
    waiting = [w for w in waiting if w["id"] in why]
    if rnd == 1 and set(why.values()) == {"no answer file"}:
        status = "PENDING"  # left over from a look at the prompt or an interrupted run, not a bad answer
elif p.returncode == 0 and out.startswith("COMPLETE"):
    status, waiting = "COMPLETE", []
elif p.returncode == 0 and out.startswith("PENDING"):
    status = "PENDING"
else:
    status, waiting = "ERROR", []
asks = gen / "asks"
asks.mkdir(exist_ok=True)
for k, w in enumerate(waiting):
    text = Path(w["prompt"]).read_text()
    if w["id"] in why and why[w["id"]] != "no answer file":
        text = f"NOTE: an earlier answer to this call was not accepted ({why[w['id']]}). Answer it again.\n\n" + text
    (asks / f"r{rnd:03d}-{k}.md").write_text(text)
m = re.search(r"(\d+) drafts decided", out)
res = {"status": status, "round": rnd, "of": info["drafts"], "n": len(waiting), "stages": [w["stage"] for w in waiting],
       "drafts": int(m.group(1)) if m else -1, "note": (out + "\n" + p.stderr)[-600:] if status == "ERROR" else ""}
with (gen / "steps.log").open("a") as f:
    f.write(json.dumps(res) + "\n")
print(json.dumps(res))
