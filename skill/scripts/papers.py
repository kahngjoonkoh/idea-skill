#!/usr/bin/env python3
"""Get the true title and abstract of every paper the scan found, then keep the chosen ones.

usage: papers.py RUN                 RUN/scan.json -> RUN/candidates.json, RUN/scan.md, and a table to choose from
       papers.py RUN ID [ID ...]     keep these candidates, in this order -> RUN/papers.json
       papers.py RUN --cited FILE    look up every paper ID in a result or report, and show the true title next to the words around it

Agents sometimes attach a wrong ID to a right title, so both are looked up here and compared. IDs that
the scan only mentions as a source are looked up too, and listed with their true titles in scan.md.
Lookups that succeed are kept in RUN/lookups.json, so running this again asks only for what is missing.
Only paper IDs leave this machine.
"""
import difflib, json, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

IDS = re.compile(r"""(?:doi:)?10\.\d{4,9}/[^\s;,()\[\]"'<>|\\]*[^\s;,()\[\]"'<>|\\.]|(?<![\d.])(?:0[7-9]|[1-9]\d)(?:0[1-9]|1[0-2])\.\d{4,5}(?!\d)|\b(?:acc-phys|adap-org|alg-geom|ao-sci|astro-ph|atom-ph|bayes-an|chao-dyn|chem-ph|cmp-lg|comp-gas|cond-mat|cs|dg-ga|funct-an|gr-qc|hep-ex|hep-lat|hep-ph|hep-th|math|math-ph|mtrl-th|nlin|nucl-ex|nucl-th|patt-sol|physics|plasm-ph|q-alg|q-bio|quant-ph|solv-int|stat|supr-con)/\d{7}""")
ARXIV = re.compile(r"^(\d{4}\.\d{4,5}|[a-z-]+(\.[A-Z]{2})?/\d{7})$")
AGENT = {"User-Agent": "paper-metadata-lookup/1.0"}


def clean(pid: str) -> str:
    pid = pid.strip()
    pid = re.sub(r"^https?://(www\.)?(arxiv|alphaxiv)\.org/(abs|pdf)/", "", pid)
    pid = re.sub(r"^https?://(dx\.)?doi\.org/", "doi:", pid)
    pid = re.sub(r"^arxiv:", "", pid, flags=re.I)
    pid = re.sub(r"^doi:\s*", "doi:", pid, flags=re.I)
    if pid.startswith("10."):
        pid = "doi:" + pid
    return re.sub(r"(\.pdf|v\d+)$", "", pid) if not pid.startswith("doi:") else pid


def squash(s):
    return re.sub(r"\s+", " ", s or "").strip()


def from_arxiv(ids):
    q = urllib.parse.urlencode({"id_list": ",".join(ids), "max_results": len(ids)})
    req = urllib.request.Request(f"https://export.arxiv.org/api/query?{q}", headers=AGENT)
    root = ET.fromstring(urllib.request.urlopen(req, timeout=40).read())
    ns, got = {"a": "http://www.w3.org/2005/Atom"}, {}
    for e in root.findall("a:entry", ns):
        pid = re.sub(r"v\d+$", "", (e.findtext("a:id", "", ns)).split("/abs/")[-1])
        got[pid] = {"title": squash(e.findtext("a:title", "", ns)), "abstract": squash(e.findtext("a:summary", "", ns)),
                    "date": e.findtext("a:published", "", ns)[:10]}
    return got


def from_openalex(ids):
    dois = {(i[4:] if i.startswith("doi:") else "10.48550/arxiv." + i).lower(): i for i in ids if not re.search(r"[|,\s]", i)}
    got, keys = {}, list(dois)
    for n in range(0, len(keys), 40):
        q = urllib.parse.urlencode({"filter": "doi:" + "|".join(keys[n:n + 40]), "per-page": 50,
                                    "select": "doi,title,publication_date,abstract_inverted_index"})
        req = urllib.request.Request(f"https://api.openalex.org/works?{q}", headers=AGENT)
        for w in json.loads(urllib.request.urlopen(req, timeout=40).read())["results"]:
            pid = dois.get((w["doi"] or "").lower().replace("https://doi.org/", ""))
            words = sorted((at, word) for word, places in (w["abstract_inverted_index"] or {}).items() for at in places)
            if pid:
                got[pid] = {"title": squash(w["title"]), "abstract": squash(" ".join(word for _, word in words)), "date": w["publication_date"] or ""}
    return got


def from_s2(ids):
    names = [("DOI:" + i[4:]) if i.startswith("doi:") else "ARXIV:" + i for i in ids]
    req = urllib.request.Request("https://api.semanticscholar.org/graph/v1/paper/batch?fields=title,abstract,publicationDate,year",
                                 data=json.dumps({"ids": names}).encode(), headers={**AGENT, "Content-Type": "application/json"})
    rows = json.loads(urllib.request.urlopen(req, timeout=40).read())
    return {i: {"title": squash(r.get("title")), "abstract": squash(r.get("abstract")),
                "date": r.get("publicationDate") or str(r.get("year") or "")} for i, r in zip(ids, rows) if r}


def lookup(ids, known=None):
    """({id: title, abstract, date}, ids whose lookup never got an answer)"""
    got, unanswered = {i: g for i, g in (known or {}).items() if i in ids}, set()
    lacking = lambda: [i for i in ids if not got.get(i, {}).get("abstract")]
    for source, wanted in ((from_arxiv, lambda: [i for i in ids if ARXIV.match(i) and i not in got]),
                           (from_openalex, lacking), (from_s2, lacking)):
        for attempt in range(3):
            todo = wanted()
            if not todo:
                break
            try:
                got.update({k: v for k, v in source(todo).items() if v["title"]})
                break
            except Exception as e:  # rate limit or timeout: wait, then try again
                print(f"  {source.__name__}: {type(e).__name__} {e}; waiting", file=sys.stderr)
                unanswered |= set(todo)
                time.sleep(4 * (attempt + 1))
    return got, {i for i in unanswered if i not in got}


def digest(scan, rows, cited) -> str:
    """The scan as something to read: disagreements first, because the best questions come from them."""
    out = ["# What the scan found", "", "## Disputed"]
    out += [f"- [{k['facet']}] {k['disagreement']} ({k['sources']})" for k in scan["disputed"]]
    out += ["", "## Established (an idea must not simply rediscover these)"]
    out += [f"- [{k['facet']}] {k['result']} ({k['source']})" for k in scan["known"]]
    out += ["", "## Sources cited above that are not in the paper list", "Check that the title fits the claim before you rely on one."]
    out += [f"- {i}: {title}" for i, title in cited]
    out += ["", "## Papers"]
    for r in sorted(rows, key=lambda r: r.get("facet", "")):
        out.append(f"- {r['id']} ({r.get('date', '')[:7]}) [{r.get('facet', '')}] **{r.get('title') or r['claimed_title']}** {'' if r['status'] == 'ok' else '(' + r['status'] + ')'}\n"
                   f"  - Found: {r.get('found', '')}\n  - Leaves open: {r.get('leaves_open', '')}")
    return "\n".join(out) + "\n"


def check_cited(run, files):
    """Agents mix up IDs and titles, so show what each cited ID really is. Whoever runs this compares the two."""
    around = {}
    for f in files:
        text = squash(f.read_text())
        for m in IDS.finditer(text):
            around.setdefault(clean(m.group()), text[max(0, m.start() - 90):m.end() + 90])
    kept = run / "lookups.json"
    got, unanswered = lookup(list(around), json.loads(kept.read_text()) if kept.exists() else None)
    for i, words in around.items():
        true = f"{got[i]['title']} ({got[i]['date'][:7]})" if i in got else "NO ANSWER from the paper servers; try again in a minute" if i in unanswered else "NOT FOUND: open it by hand or do not cite it"
        print(f"{i}\n    is:       {true}\n    cited as: ...{words}...")
    print(f"\n{sum(i in got for i in around)} of {len(around)} cited IDs found. Compare each title with what the text says it is.")


def main():
    run = Path(sys.argv[1])
    if sys.argv[2:3] == ["--cited"]:
        return check_cited(run, [Path(f) for f in sys.argv[3:]])
    if len(sys.argv) > 2:
        have = {c["id"]: c for c in json.loads((run / "candidates.json").read_text())}
        ids = [clean(i) for i in sys.argv[2:]]
        bad = [i for i in ids if i not in have or have[i]["status"] not in ("ok", "no abstract")]
        if bad or len(set(ids)) != len(ids):
            sys.exit(f"not usable: {bad or 'an ID appears twice'}")
        for i in ids:
            if have[i]["status"] == "no abstract":  # mostly older classics
                have[i]["abstract"] = f"(No abstract available; a survey note instead.) {have[i]['found']} What it leaves open: {have[i]['leaves_open']}"
        (run / "papers.json").write_text(json.dumps([have[i] for i in ids], indent=1, ensure_ascii=False))
        print(f"{len(ids)} papers kept in {run/'papers.json'}")
        return
    scan = json.loads((run / "scan.json").read_text())
    rows, seen = [], {}
    for c in scan["candidates"]:
        pid = clean(c["id"])
        if pid in seen:
            seen[pid]["facet"] += ", " + c.get("facet", "")
            continue
        seen[pid] = {**c, "id": pid}
        rows.append(seen[pid])
    text = " ".join([k["source"] for k in scan["known"]] + [k["sources"] for k in scan["disputed"]])
    others = [i for i in dict.fromkeys(clean(f) for f in IDS.findall(text)) if i not in seen]
    kept = run / "lookups.json"
    got, unanswered = lookup([r["id"] for r in rows] + others, json.loads(kept.read_text()) if kept.exists() else None)
    kept.write_text(json.dumps(got, indent=1, ensure_ascii=False))
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    for r in rows:
        g = got.get(r["id"])
        r["claimed_title"] = r.get("title", "")
        if not g:
            r["status"] = "no answer" if r["id"] in unanswered else "not found"
            continue
        close = difflib.SequenceMatcher(None, norm(r["claimed_title"]), norm(g["title"])).ratio()
        r.update(title=g["title"], abstract=g["abstract"], date=g["date"])
        r["status"] = "title differs" if close < 0.7 else ("ok" if len(g["abstract"].split()) >= 40 else "no abstract")
    (run / "candidates.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    cited = [(i, got[i]["title"] if i in got else "LOOKUP GOT NO ANSWER" if i in unanswered else "NOT FOUND, do not cite") for i in others]
    (run / "scan.md").write_text(digest(scan, rows, cited))
    for r in sorted(rows, key=lambda r: (r.get("facet", ""), r.get("date", ""))):
        extra = f"  (scan said: {r['claimed_title'][:70]})" if r["status"] == "title differs" else ""
        print(f"{r['status']:<13} {r['id']:<22} {r.get('date','')[:7]:<8} [{r.get('facet','')}] {r.get('title') or r['claimed_title']}{extra}")
    n = sum(r["status"] == "ok" for r in rows)
    print(f"\n{n} of {len(rows)} candidates usable; 'no abstract' ones can be chosen too, with the scan's note in its place."
          f"\n{sum(i in got for i in others)} of {len(others)} other cited sources found. Read {run / 'scan.md'} before choosing.")
    if scan.get("missing"):
        print(f"NO RESULT from these corners: {', '.join(scan['missing'])}. Scan them again, or say so in the report.")
    if unanswered:
        print(f"{len(unanswered)} IDs got no answer from the paper servers (busy, not wrong). Wait a minute and run this again.")


if __name__ == "__main__":
    main()
