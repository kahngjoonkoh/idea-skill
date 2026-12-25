#!/usr/bin/env python3
"""Put scores, checks and writers back together, and sort the ideas into groups.

usage: table.py RUN        RUN/scores.json + blind-key.json + checks.json + second.json + key/ -> RUN/ranking.json, and a table

The user gets the first `want` ideas (run.json); the line in the table shows where that ends.
This is the first moment to learn who wrote what. The results per writer also go to RUN/key/by-writer.json.
"""
import json, sys
from pathlib import Path
from statistics import mean, median

sys.dont_write_bytecode = True
from funnel import state

run = Path(sys.argv[1]).resolve()
load = lambda n: json.loads((run / n).read_text())
maybe = lambda n, other: load(n) if (run / n).exists() else other
info = load("run.json")
key, want = maybe("blind-key.json", {}), info.get("want")
funnel = state(run) if info["mode"] == "standard" else None
verdicts = {v["id"]: v for g in load("checks.json") for v in (g.get("verdicts") or [])}
second = {c["id"]: c for c in maybe("second.json", {"checks": []})["checks"] if c["id"] in key}
wrote = {w["id"]: w for w in load("key/writers.json")}
standing = [p for p, c in second.items() if c["stands"] != "falls"]
scores = maybe("scores.json", {"table": [], "scorers": []})
table = [t for t in scores["table"] if t["totals"] and t["id"] in standing]
NAMES = {"ideagent": "IDEAgent", "fresh": "fresh writers", "plain": "plain prompt", "user": "you"}
if standing and not table:
    sys.exit("no idea has a score yet; run score.js, save it as scores, then run this again")


def marks(p, *names):
    rows = [x for s in scores["scorers"] for x in s["scores"] if x["id"] == p and x["scored"]]
    return mean(sum(r[n] for n in names) for r in rows) if rows else 0


out = []
for rank, t in enumerate(table, 1):
    d = key[t["id"]]
    v, c = verdicts[d], second[t["id"]]
    final = {**v["final"], **{a["part"]: a["text"] for a in c["amended"]}}
    out.append({"rank": rank, "draft": d, "blind_id": t["id"], "writer": wrote[d]["writer"], "title": final["title"], "one_sentence": v["in_one_sentence"],
                "group": "strong" if t["mean"] >= 19 else "good but smaller" if t["mean"] >= 14 else "not ready",
                "mean": round(t["mean"], 1), "totals": t["totals"], "scorer_ranks": round(t["rank"], 1), "pilot_odds": median(t["pilot"]), "pilot_odds_each": t["pilot"],
                "interest_fit": round(mean(t["fit"]), 1), "boldness": round(marks(t["id"], "novelty", "significance"), 1), "weakest_point": v["weakest_point"],
                "first_verdict": v["verdict"], "changed_by_first": v.get("what_changed", ""), "changed_by_second": c["changes"], "test": c["test"], "final": final,
                "closest": v["closest"] + c["new_neighbours"], "second_check": {k: c[k] for k in ("claims", "novelty_verdict", "novelty_reason", "loophole", "bottom_line")}})
rest = [r for r in out[1:] if r["group"] != "not ready"]
bold = max(rest, key=lambda r: (r["pilot_odds"] < 50, r["boldness"], -r["pilot_odds"]), default=None)
(run / "ranking.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
if not out:
    print("Nothing to rank: no idea is left after the checks.")
for r in out:
    if want and r["rank"] == want + 1:
        print(f"    ---- the user asked for {want}: what follows stays out of the report's main part")
    print(f"{r['rank']:>2}. {r['mean']:>4} {str(r['totals']):<14} {r['group']:<16} fit {r['interest_fit']} pilot {r['pilot_odds']:.0f}% {r['draft']} [{NAMES[r['writer']]}] {r['title']}"
          f"\n      short test: {r['test']['reading']}; prior work: {r['second_check']['novelty_verdict']}")
if bold:
    print(f"\nBold pick (new and important, less likely to work): {bold['draft']} {bold['title']}")

loose = [f"{d}: no first check" for d in wrote if d not in verdicts and not wrote[d]["skip"]]
checked = {key[p] for p in second}
unchecked = [d for d, v in verdicts.items() if v["verdict"] in ("SURVIVES", "NARROWED") and d not in checked]
if not funnel:
    loose += [f"{d}: no second check" for d in unchecked]
loose += [f"{key[p]}: no score" for p in standing if p not in {t["id"] for t in table}]
if loose:
    print("\nNOT FINISHED (run the missing step again, or say so in the report)\n  " + "\n  ".join(loose))

if want and len(out) < want:
    print(f"\nONLY {len(out)} OF {want}: fewer were left after the checks" + (" and the top-up round" if funnel and funnel["rounds"] > 1 else "") + ". The report says so in its first lines.")

print("\nDROPPED")
for w in wrote.values():
    if w["skip"]:
        print(f"  {w['id']} [{NAMES[w['writer']]}] {w['skip']}: {w['about'][:150]}")
for d, v in verdicts.items():
    if v["verdict"] in ("REFUTED", "MERGED"):
        print(f"  {d} [{NAMES[wrote[d]['writer']]}] {v['verdict']} {v.get('merged_into') or ''} {v['in_one_sentence']} ({v.get('answered_by') or v['weakest_point']})")
for d in unchecked if funnel else []:  # it passed the quick check, but N + 2 others were ranked higher, or its second checker gave no answer
    reason = next((x for r in load("quick.json")["rounds"] for x in r["reasons"] if f"D{x['card']:02d}" == d), {})
    print(f"  {d} [{NAMES[wrote[d]['writer']]}] ranked below the ones that went on: {verdicts[d]['in_one_sentence']} ({reason.get('holds_it_back') or verdicts[d]['weakest_point']})")
for p, c in second.items():
    if c["stands"] == "falls":
        print(f"  {key[p]} [{NAMES[wrote[key[p]]['writer']]}] fell at the second check: {c['falls_because']}")

tally = {}
for who in dict.fromkeys(w["writer"] for w in wrote.values()):
    mine = [w["id"] for w in wrote.values() if w["writer"] == who]
    scored = [r for r in out if r["writer"] == who]
    tally[who] = {"asked": info.get("split", {}).get(who), "written": len(mine), "left out by its own judges": sum(bool(wrote[i]["skip"]) for i in mine),
                  "refuted or merged": sum(verdicts.get(i, {}).get("verdict") in ("REFUTED", "MERGED") for i in mine),
                  "fell at the second check": sum(c["stands"] == "falls" and key[p] in mine for p, c in second.items()),
                  "scored": len(scored), "mean score": round(mean(r["mean"] for r in scored), 1) if scored else None, "ranks": [r["rank"] for r in scored],
                  "strong": sum(r["group"] == "strong" for r in scored)}
(run / "key/by-writer.json").write_text(json.dumps(tally, indent=1))
print("\nBY WRITER (few ideas, and the checkers rewrote most of them: a first impression, not proof)")
for who, t in tally.items():
    print(f"  {NAMES[who]}: " + ", ".join(f"{k} {v}" for k, v in t.items() if v is not None))
if table:
    print(f"\n{len(scores['scorers'])} of 3 scorers answered. Scores are out of 24: 19 and up is strong, 14 to 18 good but smaller.")
