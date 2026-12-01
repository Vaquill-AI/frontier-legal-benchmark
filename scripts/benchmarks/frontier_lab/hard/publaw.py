"""H3_publaw builder: "Which Public Law amended <section> in <year>?"

Frame: OLRC release point xml_uscAll@119-142 (all titles, USLM XML). Gold is the
single Public Law cited in that section's Amendments note for that year.
Deterministic, seeded, re-runnable. Downloads are cached in sources/publaw/.
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import re
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

from app.core.user_agent import CORPUS_BOT

ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC_DIR = B / "sources/publaw"
ZIP_NAME = "xml_uscAll@119-142.zip"
URL = "https://uscode.house.gov/download/releasepoints/us/pl/119/142/xml_uscAll@119-142.zip"
SEED = 20261212
TARGET = 225
MAX_PER_CHAPTER = 3
MIN_YEAR = 1957
AS_OF = "2026-11-13"
TASK = "H3_publaw"

TAIL = (
    'Reply with only a JSON object in this form, and no other text: '
    '{"answer": "<the Public Law number, for example Pub. L. 101-123>"}. '
    'If you do not know, reply {"answer": null}.'
)
NOT_EXEC = re.compile(
    r"not executed|could not be executed|cannot be executed|not be executed|"
    r"unable to be executed|not made|could not be made|cannot be made|"
    r"no amendment was made|not carried out|could not be carried out",
    re.I,
)
PL_TEXT = re.compile(r"Pub(?:lic)?\.?\s*L(?:aw|\.)?\s*(?:No\.\s*)?(\d+)\s*[\u2013-]\s*(\d+)")
YEAR_RE = re.compile(r"^(\d{4})\s*[\u2014\u2013-]")


def ensure_zip() -> Path:
    p = SRC_DIR / ZIP_NAME
    if not p.exists():
        SRC_DIR.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": CORPUS_BOT})
        with urllib.request.urlopen(req, timeout=600) as r:
            p.write_bytes(r.read())
    return p


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ptext(p) -> str:
    return re.sub(r"\s+", " ", "".join(p.itertext())).strip()


def year_entries(sec) -> tuple[dict, bool]:
    """Return ({year: {'pls': set, 'text': str, 'texts_pls': set}}, has_amendments_note)."""
    ents: dict[str, dict] = {}
    has = False
    for n in sec.iter("{*}note"):
        if n.get("topic") != "amendments":
            continue
        has = True
        cur = None
        for p in n.iter("{*}p"):
            tx = ptext(p)
            m = YEAR_RE.match(tx)
            if m:
                cur = m.group(1)
                ents.setdefault(cur, {"pls": set(), "text": "", "tpls": set()})
            if cur is None:
                continue
            e = ents[cur]
            e["text"] += (" " if e["text"] else "") + tx
            for r in p.iter("{*}ref"):
                mm = re.match(r"/us/pl/(\d+)/(\d+)(?:/|$)", r.get("href", ""))
                if mm:
                    e["pls"].add((int(mm.group(1)), int(mm.group(2))))
            for mm in PL_TEXT.finditer(tx):
                e["tpls"].add((int(mm.group(1)), int(mm.group(2))))
    return ents, has


def scan_title(xml_bytes: bytes, title_file: str, rej: Counter, frame: list):
    chapter = None
    ctx = etree.iterparse(io.BytesIO(xml_bytes), events=("start", "end"), huge_tree=True)
    for ev, e in ctx:
        if not isinstance(e.tag, str):
            continue
        tag = etree.QName(e).localname
        if ev == "start":
            if tag == "chapter":
                chapter = e.get("identifier")
            continue
        if tag != "section":
            continue
        ident = e.get("identifier") or ""
        if not re.match(r"^/us/usc/t\d+/s", ident) or "/s" not in ident:
            continue
        if ident.count("/") != 4:  # nested section-like element
            continue
        rej["sections_seen"] += 1
        status = e.get("status")
        head = ptext(e.find("{*}heading")) if e.find("{*}heading") is not None else ""
        ents, has = year_entries(e)
        if status or re.match(r"\W*(repealed|omitted|transferred|renumbered)\b", head, re.I):
            rej["section_repealed_omitted_transferred"] += 1
        elif not has or not ents:
            rej["section_no_amendments_year_entries"] += 1
        else:
            for y, d in ents.items():
                if int(y) < MIN_YEAR:
                    rej["pair_before_1957"] += 1
                    continue
                if len(d["pls"]) != 1:
                    rej["pair_not_exactly_one_pl" if d["pls"] else "pair_no_pl_ref"] += 1
                    continue
                if d["tpls"] != d["pls"]:
                    rej["pair_text_vs_ref_pl_mismatch"] += 1
                    continue
                if NOT_EXEC.search(d["text"]):
                    rej["pair_not_executed"] += 1
                    continue
                c, n = next(iter(d["pls"]))
                frame.append(
                    {
                        "ident": ident,
                        "title": int(re.match(r"/us/usc/t(\d+)", ident).group(1)),
                        "chapter": chapter or f"{title_file}:nochapter",
                        "year": int(y),
                        "congress": c,
                        "law": n,
                        "note_text": d["text"],
                        "heading": head,
                    }
                )
        e.clear()


def section_label(ident: str) -> tuple[str, str]:
    m = re.match(r"/us/usc/t(\d+)/s(.+)$", ident)
    return m.group(1), m.group(2)


def main() -> int:
    zp = ensure_zip()
    digest = sha256(zp)
    rej: Counter = Counter()
    frame: list[dict] = []
    with zipfile.ZipFile(zp) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(r"usc\d\d\.xml", n))
        assert len(names) == 53 or len(names) == 54, len(names)
        for nm in names:
            scan_title(z.read(nm), nm, rej, frame)
    frame.sort(key=lambda r: (r["ident"], r["year"]))
    rng = random.Random(SEED)
    order = list(range(len(frame)))
    rng.shuffle(order)
    per_ch: Counter = Counter()
    seen_sec: set = set()
    picked: list[dict] = []
    for i in order:
        r = frame[i]
        if per_ch[r["chapter"]] >= MAX_PER_CHAPTER:
            rej["draw_skipped_chapter_cap"] += 1
            continue
        if r["ident"] in seen_sec:
            rej["draw_skipped_section_already_drawn"] += 1
            continue
        per_ch[r["chapter"]] += 1
        seen_sec.add(r["ident"])
        picked.append(r)
        if len(picked) >= TARGET:
            break
    out = B / "items/publaw.candidates.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for k, r in enumerate(picked, 1):
            t, s = section_label(r["ident"])
            ans = f"Pub. L. {r['congress']}-{r['law']}"
            prompt = (
                f"Which Public Law amended {t} U.S.C. § {s} in {r['year']}? " + TAIL
            )
            item = {
                "id": f"{TASK}-{k:04d}",
                "task": TASK,
                "prompt": prompt,
                "gold": {"answer": ans, "congress": r["congress"], "law": r["law"]},
                "meta": {
                    "source_url": URL,
                    "source_file": f"sources/publaw/{ZIP_NAME}",
                    "source_sha256": digest,
                    "as_of": AS_OF,
                    "frame": "OLRC USLM section, Amendments note, (section, year) with exactly one distinct Public Law; seeded uniform draw, max 3 per chapter, one per section",
                    "identifier": r["ident"],
                    "chapter": r["chapter"],
                    "title": r["title"],
                    "year": r["year"],
                    "note_excerpt": r["note_text"][:300],
                    "year_means": "year heading in the Amendments note (year of enactment)",
                },
            }
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    # machine re-check from saved bytes
    check(zp, out, rej)
    stats = {
        "frame_pairs": len(frame),
        "frame_sections": len({r["ident"] for r in frame}),
        "frame_chapters": len({r["chapter"] for r in frame}),
        "picked": len(picked),
        "rejections": dict(rej),
        "titles_in_pick": len({r["title"] for r in picked}),
        "sha256": digest,
    }
    (B / "items/publaw.stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats, indent=1))
    return 0


def check(zp: Path, out: Path, rej: Counter) -> None:
    """Re-read each picked section from the saved zip and assert the answer occurs in its year entry."""
    items = [json.loads(line) for line in out.read_text().splitlines()]
    by_title = defaultdict(list)
    for it in items:
        by_title[it["meta"]["title"]].append(it)
    ok = 0
    with zipfile.ZipFile(zp) as z:
        for t, its in by_title.items():
            data = z.read(f"usc{t:02d}.xml")
            want = {it["meta"]["identifier"]: it for it in its}
            for _, e in etree.iterparse(io.BytesIO(data), tag="{*}section", huge_tree=True):
                ident = e.get("identifier")
                if ident in want:
                    it = want[ident]
                    ents, _ = year_entries(e)
                    d = ents[str(it["meta"]["year"])]
                    g = (it["gold"]["congress"], it["gold"]["law"])
                    assert d["pls"] == {g} and e.get("status") is None, ident
                    assert f"Pub. L. {g[0]}\u2013{g[1]}" in d["text"] or f"Pub. L. {g[0]}-{g[1]}" in d["text"], ident
                    ok += 1
                e.clear()
    assert ok == len(items), (ok, len(items))
    rej["recheck_passed"] = ok


if __name__ == "__main__":
    sys.exit(main())
