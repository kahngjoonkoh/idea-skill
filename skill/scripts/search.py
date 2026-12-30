#!/usr/bin/env python3
"""Find and read papers without any account, for helpers that have no paper search of their own.

usage: search.py "WORDS" [--since YYYY-MM] [--max 10]     arXiv and OpenAlex; "quotes inside" keep words together
       search.py --open ID [--find "WORDS"] [--from N]    the text of an arXiv paper in parts, or only the passages with these words;
                                                          of a DOI the abstract

Only the search words and paper IDs leave this machine.
"""
import argparse, fcntl, html, json, re, sys, tempfile, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True
from papers import AGENT, ARXIV, clean, lookup, squash

PART = 24000  # characters shown at once


def fetch(url: str) -> str:
    """One request to arXiv every three seconds from this machine, as arXiv asks, however many helpers search"""
    with (Path(tempfile.gettempdir()) / "idea-arxiv-turn").open("a+") as turn:
        if "arxiv.org" in url:
            fcntl.flock(turn, fcntl.LOCK_EX)
            turn.seek(0)
            last = float(turn.read() or 0)
            time.sleep(min(3, max(0, last + 3 - time.time())))
            turn.seek(0)
            turn.truncate()
            turn.write(str(time.time()))
            turn.flush()
    return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40).read().decode(errors="replace")


def patient(what, *a):
    for wait in (5, 15, None):
        try:
            return what(*a), ""
        except Exception as e:  # busy or slow: wait, then try again
            if wait is None or getattr(e, "code", 0) == 404:
                return None, f"{type(e).__name__} {e}"
            time.sleep(wait)


def terms(words: str) -> list[str]:
    return [t.strip('"') for t in re.findall(r'"[^"]+"|[\w-]+', words) if t.strip('"')]


def arxiv(words, since, most):
    q = " AND ".join(f'all:"{t}"' for t in terms(words))
    if since:
        q += f" AND submittedDate:[{since.replace('-', '')}010000 TO 209912312359]"
    ns, found = {"a": "http://www.w3.org/2005/Atom"}, []
    for e in ET.fromstring(fetch("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": q, "max_results": most, "sortBy": "relevance"}))).findall("a:entry", ns):
        found.append((re.sub(r"v\d+$", "", e.findtext("a:id", "", ns).split("/abs/")[-1]), squash(e.findtext("a:title", "", ns)), e.findtext("a:published", "", ns)[:10], squash(e.findtext("a:summary", "", ns))))
    return found


def openalex(words, since, most):
    asked = {"search": words, "per-page": most, "select": "doi,title,publication_date,abstract_inverted_index"} | ({"filter": f"from_publication_date:{since}-01"} if since else {})
    found = []
    for w in json.loads(fetch("https://api.openalex.org/works?" + urllib.parse.urlencode(asked)))["results"]:
        text = " ".join(word for _, word in sorted((at, word) for word, places in (w["abstract_inverted_index"] or {}).items() for at in places))
        if w["doi"]:
            found.append((re.sub(r"^doi:10\.48550/arxiv\.", "", clean(w["doi"]), flags=re.I), squash(w["title"]), w["publication_date"] or "", squash(text)))
    return found


def search(words, since, most):
    seen, silent = set(), []
    for name, source in (("arXiv", arxiv), ("OpenAlex", openalex)):
        found, wrong = patient(source, words, since, most)
        if wrong:
            silent.append(f"{name} gave no answer ({wrong})")
        for pid, title, date, text in found or []:
            if pid.lower() not in seen:
                seen.add(pid.lower())
                print(f"[{pid}] {title} ({date})\n    {text[:500]}{'...' if len(text) > 500 else ''}\n")
    print(f"{len(seen)} found." + (" Fewer or other words may find more." if len(seen) < 3 else ""))
    if silent:
        print("; ".join(silent) + (". Nothing found does not mean that nothing exists." if len(silent) == 2 else "."))
    return len(silent) < 2


def body(pid: str) -> str:
    """The text of an arXiv paper, from its web version"""
    page = fetch(f"https://arxiv.org/html/{pid}")
    page = re.sub(r"(?is)<(script|style|nav|header|footer|annotation|annotation-xml)\b.*?</\1>", " ", page)
    page = re.sub(r"(?i)</?(p|div|section|h\d|li|tr|figcaption|br)\b[^>]*>", "\n", page)
    page = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return "\n".join(l for l in (squash(l) for l in page.splitlines()) if l)


def read(pid, words, begin):
    pid = clean(pid)
    got, _ = lookup([pid])
    if pid in got:
        print(f"[{pid}] {got[pid]['title']} ({got[pid]['date']})\n\nAbstract: {got[pid]['abstract'] or '(none)'}\n")
    text, wrong = patient(body, pid) if ARXIV.match(pid) else (None, "only arXiv papers can be opened in full")
    if not text or len(text) < 3000:
        print(f"The full text is not available here ({wrong or 'no web version'}): " + (f"try https://arxiv.org/pdf/{pid}" if ARXIV.match(pid) else "say that you read the abstract only") + ".")
        return pid in got
    if words:
        wanted, rows = [t.lower() for t in terms(words)], text.splitlines()
        hits = sorted(((sum(t in r.lower() for t in wanted), -i) for i, r in enumerate(rows) if any(t in r.lower() for t in wanted)), reverse=True)[:12]
        print("\n\n".join(rows[-i][:1500] for _, i in sorted(hits, key=lambda h: -h[1])) or "No passage has these words.")
    else:
        print(text[begin:begin + PART])
        if begin + PART < len(text):
            print(f"\n(This is up to character {begin + PART} of {len(text)}; go on with --from {begin + PART}.)")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("words", nargs="*")
    ap.add_argument("--since", default="")
    ap.add_argument("--max", type=int, default=10)
    ap.add_argument("--open", default="")
    ap.add_argument("--find", default="")
    ap.add_argument("--from", dest="begin", type=int, default=0)
    a = ap.parse_args()
    if a.since and not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", a.since):
        ap.error("--since takes a year and a month, such as 2026-09")
    if not a.open and not a.words:
        ap.error("say what to search for, or --open an ID")
    sys.exit(not (read(a.open, a.find, a.begin) if a.open else search(" ".join(a.words), a.since[:7], min(50, a.max))))


if __name__ == "__main__":
    main()
