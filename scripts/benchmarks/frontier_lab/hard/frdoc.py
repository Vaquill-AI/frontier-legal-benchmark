"""H4_frdoc builder: which Federal Register document amended a CFR section with effect from date D.

Frame: eCFR versions API (all titles, 2017-01-03 to 2024-12-31), a seeded sample of
amendment events (substantive, non-removed sections). For an event (title, part, date) the part
is read the day before and on the date; the section's source note (CITA) must gain exactly ONE
new Federal Register citation. The Federal Register API (no key) is then asked for rules citing
that title and part published the day of the cited rule; exactly ONE document's page range must
contain the cited page, in that volume, with an effective date equal to the event date.
Gold = that document (volume, start page, end page, document number). Saved byte for byte under
build_r3/sources/frdoc/: eCFR section XML before and after, the FR API JSON, the govinfo PDF.

Our corpus and databases are never used. Neutral agent, one request at a time.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.frdoc [--target 150]
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import random
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

import httpx

from app.core.user_agent import CORPUS_BOT

SEED = 20261213
ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC = B / "sources/frdoc"
ITEMS = B / "items"
CACHE = Path(
    "cache/r3/frdoc/cache"
)
ECFR = "https://www.ecfr.gov/api/versioner/v1"
FR = "https://www.federalregister.gov/api/v1/documents.json"
FROM, TO = "2017-01-03", "2024-12-31"
TITLES = [t for t in range(1, 51) if t != 35]
PAGES_PER_TITLE = 3
MAX_PER_PART = 3
EXAMPLE = "81 FR 22345"
TAIL = (
    'Reply with only a JSON object in this form, and no other text: {"answer": "<its Federal Register citation, '
    f'volume and first page, for example {EXAMPLE}>"}}. If you do not know, reply {{"answer": null}}.'
)

_client = httpx.Client(headers={"User-Agent": CORPUS_BOT}, timeout=120, follow_redirects=True)
_last = [0.0]
_n = [0]


def get_bytes(url: str) -> tuple[int, bytes]:
    """Cached GET (status 200 only), one request at a time, 1.5 s apart, honours Retry-After."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
    if key.exists():
        return 200, gzip.decompress(key.read_bytes())
    for _ in range(6):
        wait = _last[0] + 1.5 - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            r = _client.get(url)
        except httpx.HTTPError:
            time.sleep(20)
            continue
        _last[0] = time.monotonic()
        _n[0] += 1
        if r.status_code in (429, 500, 502, 503, 504):
            ra = r.headers.get("Retry-After", "")
            time.sleep(float(ra) if ra.isdigit() else 30)
            continue
        if r.status_code == 200:
            key.write_bytes(gzip.compress(r.content))
        return r.status_code, r.content
    return 599, b""


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- frame
def versions(title: int) -> list[dict]:
    base = f"{ECFR}/versions/title-{title}.json?issue_date%5Bgte%5D={FROM}&issue_date%5Blte%5D={TO}"
    st, b = get_bytes(base + "&page=1")
    if st != 200:
        return []
    d = json.loads(b)
    tp = int(d["meta"]["total_pages"])
    rng = random.Random(f"{SEED}-pages-{title}")
    pages = sorted(rng.sample(range(1, tp + 1), min(PAGES_PER_TITLE, tp)))
    rows: list[dict] = []
    for p in pages:
        st, b = get_bytes(base + f"&page={p}")
        if st == 200:
            rows += json.loads(b)["content_versions"]
    return rows


_CITE = re.compile(r"(\d{1,3}) FR (\d{1,6})(?:,\s*([A-Z][a-z]{2,8}\.?\s+\d{1,2},\s+\d{4}))?")
_MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def parse_date(s: str | None) -> str | None:
    if not s:
        return None
    m = re.match(r"([A-Z][a-z]{2})[a-z]*\.?\s+(\d{1,2}),\s+(\d{4})", s)
    if not m or m.group(1) not in _MONTHS:
        return None
    return f"{m.group(3)}-{_MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"


def cites(cita: str) -> dict[tuple[int, int], str | None]:
    return {(int(v), int(p)): parse_date(d) for v, p, d in _CITE.findall(cita)}


def part_sections(title: int, part: str, date: str) -> dict[str, str]:
    st, b = get_bytes(f"{ECFR}/full/{date}/title-{title}.xml?part={quote(part)}")
    if st != 200:
        return {}
    root = ET.fromstring(b)
    out: dict[str, str] = {}
    for el in root.iter():
        if el.get("TYPE") == "SECTION" and el.get("N"):
            out[el.get("N")] = " ".join(" ".join("".join(c.itertext()) for c in el.findall(".//CITA")).split())
    return out


def fr_lookup(title: int, part: str, vol: int, page: int, pub: str | None, event: str):
    """-> (doc | None, reject_reason | None, n_containing)."""
    if pub:
        lo = hi = pub
    else:
        y = vol + 1935
        lo, hi = f"{y}-01-01", f"{y}-12-31"
    flds = "&".join(
        f"fields%5B%5D={f}"
        for f in "document_number citation start_page end_page effective_on publication_date type title pdf_url html_url".split()
    )
    u = (
        f"{FR}?conditions%5Bcfr%5D%5Btitle%5D={title}&conditions%5Bcfr%5D%5Bpart%5D={quote(part)}"
        f"&conditions%5Bpublication_date%5D%5Bgte%5D={lo}&conditions%5Bpublication_date%5D%5Blte%5D={hi}&{flds}&per_page=1000"
    )
    st, b = get_bytes(u)
    if st != 200:
        return None, f"fr_api_status_{st}", 0
    docs = json.loads(b).get("results", [])
    hit = []
    for d in docs:
        m = re.match(r"(\d+) FR (\d+)", d.get("citation") or "")
        if m and int(m.group(1)) == vol and d.get("start_page") and d.get("end_page") and d["start_page"] <= page <= d["end_page"]:
            hit.append(d)
    if not hit:
        return None, "fr_api_no_document_for_page", 0
    if len(hit) > 1:
        return None, "fr_api_several_documents_contain_page", len(hit)
    d = hit[0]
    if d.get("type") != "Rule":
        return None, f"fr_document_type_{d.get('type')}", 1
    if d.get("effective_on") != event:
        return None, "fr_effective_date_differs_from_event", 1
    d["_url"] = u
    return d, None, 1


def find_candidates(target: int, report: dict) -> list[dict]:
    per_title: dict[int, list[tuple]] = {}
    for t in TITLES:
        rows = versions(t)
        g = defaultdict(set)
        for r in rows:
            if r["type"] == "section" and r["substantive"] and not r["removed"] and FROM <= r["date"] <= TO and r.get("part"):
                g[(t, r["part"], r["date"])].add(r["identifier"])
        keys = sorted(g)
        random.Random(f"{SEED}-groups-{t}").shuffle(keys)
        per_title[t] = [(k, sorted(g[k])) for k in keys]
        log("title", t, "rows", len(rows), "groups", len(keys), "requests", _n[0])
    report["frame_events"] = sum(len(s) for v in per_title.values() for _, s in v)
    report["frame_groups"] = sum(len(v) for v in per_title.values())
    cands: list[dict] = []
    seen_docs: set[str] = set()
    per_part: dict[tuple, int] = defaultdict(int)
    rej = report.setdefault("rejections", defaultdict(int))
    idx = {t: 0 for t in TITLES}
    groups_done = 0
    while len(cands) < target and any(idx[t] < len(per_title[t]) for t in TITLES) and groups_done < 1500:
        for t in TITLES:
            if idx[t] >= len(per_title[t]) or len(cands) >= target:
                continue
            (title, part, date), secs = per_title[t][idx[t]]
            idx[t] += 1
            groups_done += 1
            prev = (dt.date.fromisoformat(date) - dt.timedelta(days=1)).isoformat()
            a, b = part_sections(title, part, date), part_sections(title, part, prev)
            if not a or not b:
                rej["part_absent_before_or_after"] += len(secs)
                continue
            for sid in secs[:60]:
                report["events_examined"] = report.get("events_examined", 0) + 1
                if sid not in a or sid not in b:
                    rej["section_absent_before_or_after"] += 1
                    continue
                new = {k: v for k, v in cites(a[sid]).items() if k not in cites(b[sid])}
                if len(new) != 1:
                    rej["new_cita_citations_%s" % ("0" if not new else "2plus")] += 1
                    continue
                (vol, page), pub = next(iter(new.items()))
                doc, why, _ = fr_lookup(title, part, vol, page, pub, date)
                if not doc:
                    rej[why] += 1
                    continue
                if doc["document_number"] in seen_docs:
                    rej["document_already_used"] += 1
                    continue
                if per_part[(title, part)] >= MAX_PER_PART:
                    rej["part_cap_3"] += 1
                    continue
                seen_docs.add(doc["document_number"])
                per_part[(title, part)] += 1
                cands.append(dict(title=title, part=part, section=sid, date=date, prev=prev, vol=vol, page=page, pub=pub, doc=doc, cita=a[sid]))
                log("CAND", len(cands), title, sid, date, doc["citation"], doc["document_number"], "req", _n[0])
    report["groups_examined"] = groups_done
    return cands


# ---------------------------------------------------------------- sources + items
def month_day(date: str) -> str:
    d = dt.date.fromisoformat(date)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def save(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def build_item(n: int, c: dict) -> dict | None:
    iid = f"H4_frdoc-{n:04d}"
    d = c["doc"]
    sec_url = lambda dd: f"{ECFR}/full/{dd}/title-{c['title']}.xml?section={quote(c['section'])}"
    cite_s = f"{c['vol']} FR {c['page']}"

    def section_cita(xml: bytes, sid: str | None) -> str | None:
        root = ET.fromstring(xml)
        for el in root.iter():
            if el.get("TYPE") == "SECTION" and (sid is None or el.get("N") == sid):
                return " ".join(" ".join("".join(x.itertext()) for x in el.findall(".//CITA")).split())
        return None

    out = {}
    for tag, dd in (("before", c["prev"]), ("after", c["date"])):
        # The section endpoint can serve the later version for the day-before date; the part
        # endpoint (what the frame was read from) is the fallback, kept only when small.
        url = sec_url(dd)
        st, b = get_bytes(url)
        ok = st == 200 and (cite_s in (section_cita(b, None) or "")) == (tag == "after")
        if not ok:
            url = f"{ECFR}/full/{dd}/title-{c['title']}.xml?part={quote(c['part'])}"
            st, b = get_bytes(url)
            if st != 200 or len(b) > 2_000_000:
                return None
            ok = (cite_s in (section_cita(b, c["section"]) or "")) == (tag == "after")
            if not ok:
                return None
        out[tag] = (url, b)
    fr_json = get_bytes(d["_url"])[1]
    fr = [x for x in json.loads(fr_json)["results"] if x["document_number"] == d["document_number"]]
    assert len(fr) == 1 and fr[0]["start_page"] <= c["page"] <= fr[0]["end_page"]
    assert fr[0]["citation"] == f"{c['vol']} FR {fr[0]['start_page']}" and fr[0]["effective_on"] == c["date"]
    base = SRC / iid
    hashes = {}
    files = {}
    for tag in ("before", "after"):
        files[f"ecfr_{tag}"] = (f"sources/frdoc/{iid}/ecfr_section_{tag}.xml", out[tag][1], out[tag][0])
    files["fr_api"] = (f"sources/frdoc/{iid}/fr_api_documents.json", fr_json, d["_url"])
    pdf_url = fr[0].get("pdf_url")
    if pdf_url:
        st, pb = get_bytes(pdf_url)
        if st == 200 and len(pb) < 4_000_000 and pb[:4] == b"%PDF":
            files["fr_pdf"] = (f"sources/frdoc/{iid}/fr_document.pdf", pb, pdf_url)
    for k, (rel, data, url) in files.items():
        hashes[k] = dict(file=rel, url=url, sha256=save(B / rel, data))
    fd = fr[0]
    sect = f"{c['title']} C.F.R. § {c['section']}"
    return {
        "id": iid,
        "task": "H4_frdoc",
        "prompt": f"Which Federal Register document amended {sect} with effect from {month_day(c['date'])}? {TAIL}",
        "gold": {
            "volume": c["vol"],
            "start_page": fd["start_page"],
            "end_page": fd["end_page"],
            "citation": fd["citation"],
            "document_number": fd["document_number"],
        },
        "meta": {
            "source_url": hashes["fr_api"]["url"],
            "source_file": hashes["fr_api"]["file"],
            "source_sha256": hashes["fr_api"]["sha256"],
            "as_of": c["date"],
            "frame": "eCFR versions API amendment event; section source note gained exactly one new FR citation; FR API document whose page range contains it, effective date equal to the event date",
            "cfr_title": c["title"],
            "cfr_part": c["part"],
            "cfr_section": c["section"],
            "event_date": c["date"],
            "ecfr_cited_page": c["page"],
            "document_title": fd.get("title"),
            "publication_date": fd.get("publication_date"),
            "fr_html_url": fd.get("html_url"),
            "sources": hashes,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=150)
    args = ap.parse_args()
    report: dict = {}
    cands = find_candidates(args.target + 30, report)
    items, bad = [], 0
    rng = random.Random(SEED)
    order = list(range(len(cands)))
    rng.shuffle(order)
    for i in order:
        if len(items) >= args.target:
            break
        it = build_item(len(items) + 1, cands[i])
        if it is None:
            bad += 1
            report.setdefault("rejections", {})["saved_bytes_recheck_failed"] = bad
            continue
        items.append(it)
        log("ITEM", it["id"], it["prompt"][:80])
    ITEMS.mkdir(parents=True, exist_ok=True)
    with open(ITEMS / "frdoc.candidates.jsonl", "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    report["candidates_written"] = len(items)
    report["requests"] = _n[0]
    json.dump(report, open(CACHE.parent / "report.json", "w"), indent=1)
    log(json.dumps(report, indent=1))


if __name__ == "__main__":
    sys.exit(main())
