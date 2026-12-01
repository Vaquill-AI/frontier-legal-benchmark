"""H9_agency builder: one fact from an MSPB Board decision or a DOJ Office of Legal Counsel opinion.

MSPB (mspb.gov JSON manifests, precedential + nonprecedential): the manifests only list decisions
issued 2018 onward and in practice 2022 to 2026, so the draw is stratified evenly over the years
the manifests hold. Per year: 12 disposition questions and 12 decision-date questions, 2 of each
on precedential decisions. Disposition gold = the single operative verb in the Board's first
paragraph (uppercase in the decision), mixed dispositions rejected.

OLC (justice.gov/olc): deep pagination and facets 403, so the frame is the 44 bound volumes
(Op. O.L.C. vols 1 to 44, 1977 to 2020) plus the 10 slip opinions on page 0 of the listing.
Gold = issue date or addressee read from the opinion header in the saved PDF text.

Our corpus and databases are never used. Neutral agent, one request at a time.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.agency
"""

from __future__ import annotations

import hashlib
import html
import json
import random
import re
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

import httpx

from app.core.user_agent import CORPUS_BOT
from scripts.benchmarks.frontier_lab.hard.grade_agency import accept_variants

SEED = 20261217
ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC = B / "sources/agency"
MSPB_DIR = SRC / "mspb"
VOL_DIR = SRC / "olc_vols"
SLIP_DIR = SRC / "olc_slips"
TASK = "H9_agency"
TAIL = ' Reply with only a JSON object in this form, and no other text: {"answer": "<%s>"}. If you do not know, reply {"answer": null}.'

MSPB_BASE = "https://www.mspb.gov/decisions"
OLC_BASE = "https://www.justice.gov"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
MON_RX = "(" + "|".join(MONTHS) + ")"

rejects: list[tuple[str, str]] = []
_client = httpx.Client(headers={"User-Agent": CORPUS_BOT}, follow_redirects=True, timeout=120)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def get(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1.0)
    try:
        r = _client.get(url)
    except httpx.HTTPError as e:
        rejects.append((url, f"download error {type(e).__name__}"))
        return False
    if r.status_code != 200 or len(r.content) < 1000:
        rejects.append((url, f"download status {r.status_code}"))
        return False
    dest.write_bytes(r.content)
    return True


def pdftext(p: Path, layout: bool = False, first: int | None = None, last: int | None = None) -> str:
    cmd = ["pdftotext"] + (["-layout"] if layout else [])
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    out = subprocess.run(cmd + [str(p), "-"], capture_output=True, text=True, errors="replace").stdout
    return out


def ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# --------------------------------------------------------------------------- MSPB

DOCKET_RX = re.compile(r"^[A-Z]{2}-[0-9A-Z]{3,4}-\d{2}-\d{4}-[A-Z]-\d$")
VERB_RX = re.compile(r"\b(AFFIRM|REVERSE|VACATE|REMAND|DISMISS)(?:ED|S)?\b")
BAD_RX = re.compile(r"as modified|in part|modif|forward|except|\bsupplement", re.I)
DATE_RX = re.compile(r"DATE:\s*" + MON_RX + r"\s+(\d{1,2}),\s*(\d{4})")
PREC_DATE_RX = re.compile(r"^" + MON_RX + r" (\d{1,2}), (\d{4})\s*$", re.M)
ORDER_TITLES = {"final order", "final_order", "finalorder", "final order [redacted]", "remand order", "remand_order",
                "order", "opinion and order", "opinion_and_order"}


def iso_from_slash(s: str) -> str:
    return s.replace("/", "-")


def fetch_manifests() -> list[dict]:
    rows = []
    for kind, name in (("precedential", "PrecedentialDecisions_Manifest_Table.json"),
                       ("nonprecedential", "NonPrecedentialDecisions_Manifest_Table.json")):
        dest = SRC / f"manifest_{kind}.json"
        assert get(f"{MSPB_BASE}/{kind}/{name}", dest), name
        for r in json.loads(dest.read_text())["data"]:
            r["kind"] = kind
            rows.append(r)
    return rows


def parse_disposition(text: str) -> tuple[str | None, str]:
    """Return (answer, phrase) or (None, reason). text = the whole decision text.

    Operative verbs are the uppercase AFFIRM / REVERSE / VACATE / REMAND / DISMISS the Board
    prints in its own order sentences; exactly one distinct verb may occur in the whole decision."""
    t = ws(text).replace("REMAND ORDER", "").replace("Remand Order", "")
    sents = [s for s in re.split(r"(?<=[.])\s+", t) if VERB_RX.search(s)]
    verbs = {m.group(1) for s in sents for m in VERB_RX.finditer(s)}
    if not verbs:
        return None, "no operative verb in the fixed list"
    if len(verbs) > 1:
        return None, "mixed disposition " + "+".join(sorted(verbs))
    bad = [s for s in sents if BAD_RX.search(s) or re.search(r"\bbut\b", s)]
    if bad or re.search(r"\bAS MODIFIED\b|\bMODIFIED\b", t):
        return None, "qualified disposition (modified/in part/forward/except)"
    if not re.search(r"\b(DENY|GRANT)\b|ORDER", sents[0]) and not re.search(r"initial decision|petition for review|appeal", sents[0]):
        return None, "operative sentence not about the initial decision or petition"
    return verbs.pop().lower(), sents[0]


def build_mspb(rng_seed: int) -> list[dict]:
    rows = fetch_manifests()
    dockets = Counter(r["DOCKET_NBR"] for r in rows)
    frame = []
    for r in rows:
        y = r["ISSUED_DATE"][:4]
        if dockets[r["DOCKET_NBR"]] != 1:
            rejects.append((r["FILE_NAME"], "docket not unique in manifests"))
            continue
        if not DOCKET_RX.match(r["DOCKET_NBR"]):
            continue
        if r["kind"] == "nonprecedential" and r["DOCTITLE"].strip().lower() not in ORDER_TITLES:
            continue
        frame.append(r)
    by_year: dict[str, list[dict]] = defaultdict(list)
    for r in frame:
        by_year[r["ISSUED_DATE"][:4]].append(r)
    years = sorted(y for y in by_year if len(by_year[y]) >= 100)
    print("MSPB frame", len(frame), {y: len(by_year[y]) for y in sorted(by_year)}, "strata", years)
    items = []
    for y in years:
        rng = random.Random(f"{rng_seed}-mspb-{y}")
        prec = [r for r in by_year[y] if r["kind"] == "precedential"]
        non = [r for r in by_year[y] if r["kind"] == "nonprecedential"]
        rng.shuffle(prec)
        rng.shuffle(non)
        for qtype in ("disposition", "date"):
            # precedential Opinions and Orders put the operative order at the end and are mixed
            # far more often: their gold is the decision date only (4 per year).
            for pool, quota in (((prec, 4 if qtype == "date" else 0), (non, 12 if qtype == "disposition" else 8))):
                got = 0
                while pool and got < quota:
                    r = pool.pop()
                    it = mspb_item(r, qtype)
                    if it:
                        items.append(it)
                        got += 1
                if got < quota:
                    print("short", y, qtype, "prec" if pool is prec else "non", got)
    return items


def mspb_item(r: dict, qtype: str) -> dict | None:
    kind = r["kind"]
    fn = r["FILE_NAME"]
    dest = MSPB_DIR / kind / fn
    url = f"{MSPB_BASE}/{kind}/{quote(fn)}"
    if not get(url, dest):
        return None
    first = pdftext(dest, first=1, last=2)
    docket = r["DOCKET_NBR"]
    if docket not in re.sub(r"\s+", "", first):
        rejects.append((fn, "docket not found in PDF text"))
        return None
    if kind == "precedential":
        m = PREC_DATE_RX.search(first)
        if "Docket Nos" in first or (r["DECISION_NUMBER"].strip() and r["DECISION_NUMBER"].strip() not in first):
            rejects.append((fn, "precedential: multiple dockets or citation not on page 1"))
            return None
    else:
        m = DATE_RX.search(first)
    if not m:
        rejects.append((fn, "no DATE: header in PDF"))
        return None
    pdf_date = f"{int(m.group(3)):04d}-{MONTHS.index(m.group(1)) + 1:02d}-{int(m.group(2)):02d}"
    man_date = iso_from_slash(r["ISSUED_DATE"])
    if pdf_date != man_date:
        rejects.append((fn, f"manifest date {man_date} != PDF header {pdf_date}"))
        return None
    year = int(man_date[:4])
    cite = r["DECISION_NUMBER"].strip()
    ref = f"MSPB docket {docket}" + (f" ({cite})" if cite else "")
    meta = {
        "source_url": url, "source_file": str(dest.relative_to(B)), "source_sha256": sha(dest), "as_of": None,
        "frame": f"mspb.gov {kind} manifest, stratum decision year {year}, seed {SEED}",
        "decision_year": year, "post_2025": year >= 2026, "precedential": kind == "precedential",
        "docket": docket, "decision_number": cite or None, "manifest_issued_date": man_date,
        "pdf_header_date": pdf_date, "doctitle": r["DOCTITLE"].strip(),
    }
    if qtype == "date":
        gold = {"type": "date", "answer": man_date}
        prompt = (f"On what date did the Merit Systems Protection Board issue its decision in {ref}? "
                  "Give the date as YYYY-MM-DD." + TAIL % "YYYY-MM-DD")
    else:
        full = pdftext(dest)
        ans, phrase = parse_disposition(full)
        if ans is None:
            rejects.append((fn, "disposition: " + phrase))
            return None
        assert ws(phrase) in ws(full), "phrase must occur in the PDF"
        gold = {"type": "disposition", "answer": ans}
        meta["source_phrase"] = phrase
        prompt = (f"In {ref}, what single disposition did the Merit Systems Protection Board order in its "
                  f"decision issued in {year}: affirm, reverse, vacate, remand or dismiss? "
                  "A final order that denies a petition for review and leaves the initial decision in place "
                  "counts as affirm." + TAIL % "one of affirm, reverse, vacate, remand, dismiss")
    return {"task": TASK, "prompt": prompt, "gold": gold, "meta": meta}


# --------------------------------------------------------------------------- OLC

DATE_LINE = re.compile(r"^ {15,}" + MON_RX + r" (\d{1,2}), (\d{4})\s*$")
MO_RX = re.compile(r"^\s*MEMORANDUM OPINION FOR\b\s*(.*)$")


def garbled(s: str) -> bool:
    return any(len(t) == 1 and t.islower() and t != "a" for t in re.findall(r"[A-Za-z]+", s))


def title_case(s: str) -> str:
    small = {"of", "the", "and", "for", "on", "in", "to", "a"}
    out = []
    for i, w in enumerate(s.lower().split()):
        out.append(w if (w in small and i) else w[:1].upper() + w[1:])
    return " ".join(out)


def parse_addressee(lines: list[str]) -> str | None:
    """lines: addressee block after 'FOR' (already stripped, non blank). Return canonical office string."""
    parts: list[str] = []
    for ln in lines:
        if parts and (parts[-1].endswith(",") or parts[-1] == "THE" or
                      re.search(r"\b(ON|OF|THE|AND|FOR|TO|AT|IN)$", parts[-1])):
            parts[-1] += " " + ln
        else:
            parts.append(ln)
    s = ", ".join(parts)
    s = re.sub(r"^THE\s+", "", s.strip())
    if not s or re.search(r"[\d.;:()*]", s) or " AND THE " in s or garbled(s) or s != s.upper():
        return None
    return title_case(re.sub(r",\s*,", ",", s))


def parse_volume(path: Path, vol_year: int) -> list[dict]:
    lines = pdftext(path, layout=True).split("\n")
    out = []
    for d, line in enumerate(lines):
        m = DATE_LINE.match(line)
        if not m:
            continue
        j = d + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        mo = MO_RX.match(lines[j]) if j < len(lines) and j - d <= 4 else None
        tag = f"{path.name}:{d}"
        if not mo:
            continue
        iso = f"{int(m.group(3)):04d}-{MONTHS.index(m.group(1)) + 1:02d}-{int(m.group(2)):02d}"
        if abs(int(m.group(3)) - vol_year) > 2:
            rejects.append((tag, f"date year {m.group(3)} far from volume year {vol_year}"))
            continue
        # addressee block
        block, k = [], j
        rest = mo.group(1).strip()
        if rest:
            block.append(rest)
        k = j + 1
        while k < len(lines) and lines[k].strip() and len(block) < 4:
            block.append(lines[k].strip())
            k += 1
        # title: walk up from the date line
        i = d - 1
        while i >= 0 and not lines[i].strip():
            i -= 1
        while i >= 0:
            if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) < 6:
                i -= 1
            elif not lines[i].strip() and i >= 1 and lines[i - 1].strip() and len(lines[i - 1]) - len(lines[i - 1].lstrip()) < 6:
                i -= 1
            else:
                break
        summary = ws(" ".join(lines[i + 1:d]))
        tl = []
        while i >= 0 and lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) >= 6 and not lines[i].strip().isdigit():
            tl.insert(0, lines[i].strip())
            i -= 1
        title = ws(" ".join(tl))
        if not title or len(title) < 15:
            rejects.append((tag, "no title found"))
            continue
        if re.search(r"[–—]", title) or title.endswith("-") or any(t.endswith("-") for t in tl):
            rejects.append((tag, "title has a dash or hyphenation"))
            continue
        if garbled(title) or garbled(" ".join(block)) or len(re.findall(r"\b[a-z]\b", summary.replace(" a ", " "))) > 1:
            rejects.append((tag, "OCR garbled header"))
            continue
        if title[0].islower() or re.search(r"[^\x20-\x7e’“”]", title):
            rejects.append((tag, "title not clean"))
            continue
        addr = parse_addressee(block)
        out.append({"title": title, "date": iso, "addressee": addr, "addressee_raw": ws(" ".join(block)),
                    "volume_file": path, "vol_year": vol_year, "tag": tag})
        if addr is None:
            rejects.append((tag + " (addressee only)", f"addressee not clean: {ws(' '.join(block))[:60]}"))
    return out


def olc_frame() -> list[dict]:
    h = SRC / "olc_volumes_page.html"
    assert get(f"{OLC_BASE}/olc/opinions-volume", h)
    page = h.read_text()
    vols = []
    for m in re.finditer(r'<a href="([^"]+)"[^>]*>(Volume [^<]+)</a>\s*\(([^)]*)\)', page):
        if not m.group(3).isdigit():
            continue
        vols.append((m.group(1), m.group(2).replace(" ", "").lower(), int(m.group(3))))
    cands = []
    for href, name, year in vols:
        dest = VOL_DIR / f"op-olc-{name}-{year}.pdf"
        if not get(OLC_BASE + html.unescape(href), dest):
            continue
        for o in parse_volume(dest, year):
            o["source_url"] = OLC_BASE + html.unescape(href)
            o["volume"] = name.replace("volume", "")
            cands.append(o)
    # slip opinions on page 0
    lp = SRC / "olc_listing_page0.html"
    get(f"{OLC_BASE}/olc/opinions", lp)
    htmltxt = lp.read_text()
    for blk in htmltxt.split('views-row">')[1:]:
        m = re.search(r'href="(/olc/media/(\d+)/dl)"[^>]*>\s*<span[^>]*>(.*?)</span>', blk, re.S)
        d = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})', blk)
        if not (m and d):
            continue
        dest = SLIP_DIR / f"olc-media-{m.group(2)}.pdf"
        if not get(OLC_BASE + m.group(1), dest):
            continue
        title = ws(html.unescape(re.sub(r"<[^>]+>", "", m.group(3))))
        text = pdftext(dest, layout=True, first=1, last=2).split("\n")
        addr, raw = None, ""
        for n, ln in enumerate(text):
            mo = MO_RX.match(ln)
            if mo:
                block = ([mo.group(1).strip()] if mo.group(1).strip() else [])
                k = n + 1
                while k < len(text) and text[k].strip() and len(block) < 4:
                    block.append(text[k].strip())
                    k += 1
                addr, raw = parse_addressee(block), ws(" ".join(block))
                break
        if re.search(r"[–—]", title):
            rejects.append((dest.name, "slip title has a dash"))
            continue
        pdf_date = d.group(1)
        long = f"{MONTHS[int(pdf_date[5:7]) - 1]} {int(pdf_date[8:10])}, {pdf_date[:4]}"
        if long not in ws(pdftext(dest, first=1, last=2)):
            rejects.append((dest.name, "listing date not printed on PDF page 1-2"))
            continue
        cands.append({"title": title, "date": pdf_date, "addressee": addr, "addressee_raw": raw,
                      "volume_file": dest, "vol_year": int(pdf_date[:4]), "tag": dest.name, "volume": None,
                      "source_url": OLC_BASE + m.group(1)})
    return cands


_TXT: dict[tuple[str, bool], str] = {}


def cached_text(path: Path, slip: bool) -> str:
    key = (str(path), slip)
    if key not in _TXT:
        _TXT[key] = ws(pdftext(path, layout=True, first=1, last=2) if slip else pdftext(path, layout=True))
    return _TXT[key]


def olc_verify(o: dict) -> bool:
    """Re-check gold from the saved bytes: title, then date, then addressee in reading order."""
    slip = o["volume"] is None
    txt = cached_text(o["volume_file"], slip)
    long = f"{MONTHS[int(o['date'][5:7]) - 1]} {int(o['date'][8:10])}, {o['date'][:4]}"
    if slip:
        return long in txt and (o["addressee"] is None or o["addressee_raw"] in txt)
    for m in re.finditer(re.escape(o["title"]), txt):
        t = m.start()
        if long in txt[t: t + 3000] and (o["addressee"] is None or o["addressee_raw"] in txt[t: t + 3500]):
            return True
    return False


def olc_prompt(o: dict, qtype: str) -> tuple[str, dict]:
    where = f" (Opinions of the Office of Legal Counsel, volume {o['volume'].upper()})" if o["volume"] else ""
    if qtype == "date":
        return (f'On what date was the Office of Legal Counsel opinion titled "{o["title"]}"{where} issued? '
                "Give the date as YYYY-MM-DD." + TAIL % "YYYY-MM-DD",
                {"type": "date", "answer": o["date"]})
    return (f'The Office of Legal Counsel opinion titled "{o["title"]}"{where} is a memorandum opinion addressed '
            "to a federal official. Give the official's title and the department or agency, if the opinion "
            "names one, in the form 'Title, Department or Agency'." + TAIL % "official's title, department or agency",
            {"type": "addressee", "answer": o["addressee"], "accept": accept_variants(o["addressee"])})


def build_olc(rng_seed: int, n: int = 60) -> list[dict]:
    cands = olc_frame()
    titles = Counter(c["title"] for c in cands)
    ok = []
    for c in cands:
        if titles[c["title"]] > 1:
            rejects.append((c["tag"], "duplicate title in frame"))
            continue
        if not olc_verify(c):
            rejects.append((c["tag"], "gold not re-found in PDF text"))
            continue
        ok.append(c)
    by_year: dict[int, list[dict]] = defaultdict(list)
    for c in ok:
        by_year[int(c["date"][:4])].append(c)
    print("OLC frame", len(cands), "verified", len(ok), "years", len(by_year))
    rng = random.Random(f"{rng_seed}-olc")
    for y in by_year:
        rng.shuffle(by_year[y])
    years = sorted(by_year)
    order: list[int] = []
    while len(order) < n * 3 and any(by_year.values()):
        ys = [y for y in years if by_year[y]]
        rng.shuffle(ys)
        order += ys
    items, want = [], {"date": n // 2, "addressee": n // 2}
    for y in order:
        if len(items) >= n or not by_year[y]:
            continue
        o = by_year[y].pop()
        qs = [q for q in ("date", "addressee") if want[q] > 0 and (q != "addressee" or o["addressee"])]
        if not qs:
            continue
        q = rng.choice(qs)
        want[q] -= 1
        prompt, gold = olc_prompt(o, q)
        items.append({"task": TASK, "prompt": prompt, "gold": gold, "meta": {
            "source_url": o["source_url"], "source_file": str(o["volume_file"].relative_to(B)),
            "source_sha256": sha(o["volume_file"]), "as_of": None,
            "frame": f"OLC {'slip opinion listing page 0' if o['volume'] is None else 'bound volume ' + o['volume']}, "
                     f"stratum year {y}, seed {SEED}",
            "decision_year": y, "post_2025": y >= 2026, "olc_title": o["title"], "olc_volume": o["volume"],
            "addressee_raw": o["addressee_raw"], "opinion_date": o["date"], "locator": o["tag"]}})
    return items


def main() -> None:
    items = build_mspb(SEED) + build_olc(SEED)
    for i, it in enumerate(items, 1):
        it["id"] = f"{TASK}-{i:04d}"
    out = B / "items/agency.candidates.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for it in items:
            f.write(json.dumps({k: it[k] for k in ("id", "task", "prompt", "gold", "meta")}, ensure_ascii=False) + "\n")
    # drop saved volumes no item rests on
    used = {it["meta"]["source_file"] for it in items}
    for p in list(VOL_DIR.glob("*.pdf")) + list(SLIP_DIR.glob("*.pdf")):
        if str(p.relative_to(B)) not in used:
            p.unlink()
    (B / "items/agency.rejects.json").write_text(json.dumps(rejects, indent=1))
    c = Counter((it["gold"]["type"], it["meta"]["decision_year"]) for it in items)
    print(len(items), "items;", Counter(it["gold"]["type"] for it in items), "rejects", len(rejects))
    print(sorted(c.items()))


if __name__ == "__main__":
    main()
