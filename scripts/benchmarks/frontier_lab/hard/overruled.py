"""H7_overruled builder: 'As of June 30, 2022, had SCOTUS overruled <case>?'

Gold = GPO Constitution Annotated 2022 edition, 'Table of Supreme Court Decisions Overruled by Subsequent
Decision' (govinfo GPO-CONAN-2022-42.pdf). Controls = U.S. Reports decisions not in that table.
Deterministic (seed 20261216). Downloads are cached; one request at a time; neutral CORPUS_BOT agent.

Run: .venv/bin/python scripts/benchmarks/frontier_lab/hard/overruled.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import overruled_parse as P  # noqa: E402

REPO = HERE.parents[3]
B = REPO / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC = B / "sources/overruled"
ITEMS = B / "items"
CACHE = Path(os.environ.get(
    "OVERRULED_CACHE",
    "cache/r3/overruled_b/dl"))
SEED = 20261216
TASK = "H7_overruled"
N_OVERRULED, N_CONTROL = 120, 60
CONAN_URL = "https://www.govinfo.gov/content/pkg/GPO-CONAN-2022/pdf/GPO-CONAN-2022-42.pdf"
CONAN = SRC / "GPO-CONAN-2022-42.pdf"
UA = "Mozilla/5.0 (compatible; CorpusBot/1.0)"  # app.core.user_agent.CORPUS_BOT
SC = "https://www.supremecourt.gov"
LIMITING = ("in part", "plurality", "concurring", "dissent")

PROMPT = ("As of June 30, 2022, had the Supreme Court of the United States overruled {name}, {cite} ({year})? "
          "If it had, give the U.S. Reports citation (volume and page) of the decision that overruled it, for example "
          "372 U.S. 335. If it had not been overruled, answer \"not overruled\". "
          "Reply with only a JSON object in this form, and no other text: {{\"answer\": \"<the U.S. Reports citation of the "
          "decision that overruled it, or not overruled>\"}}. If you do not know, reply {{\"answer\": null}}.")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def fetch(url: str, dest: Path, tries: int = 4) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as r, open(dest.with_suffix(".tmp"), "wb") as f:
                while True:
                    ch = r.read(1 << 20)
                    if not ch:
                        break
                    f.write(ch)
            os.replace(dest.with_suffix(".tmp"), dest)
            time.sleep(1)
            return dest
        except Exception as e:  # noqa: BLE001
            print("fetch retry", url, e, file=sys.stderr)
            time.sleep(5 * (t + 1))
    raise RuntimeError(f"fetch failed {url}")


def norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def name_key(s: str) -> str:
    s = norm(s).lower().replace("&", "and")
    s = re.sub(r"\bv\.?\b", "v", s)
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def cite_str(vol: int, page: int) -> str:
    return f"{vol} U.S. {page}"


# ---------------------------------------------------------------- table parse + verification
def layout_rows(pdf: Path, page_no: int) -> list[list[str]]:
    """Independent extraction (pdftotext -layout): returns rows as lists of lines, split at the year-of-overruling column."""
    txt = subprocess.run(["pdftotext", "-layout", "-f", str(page_no), "-l", str(page_no), str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    rows: list[list[str]] = []
    for ln in txt.split("\n"):
        if re.search(r"\S.{20,}?\s{3,}(1[789]\d\d|20[0-2]\d)\s{3,}\S", ln) or re.match(r"^\S.*\s{3,}(1[789]\d\d|20[0-2]\d)\s{2,}", ln):
            rows.append([ln])
        elif rows:
            rows[-1].append(ln)
    return rows


def squash(s: str) -> str:
    return re.sub(r"\s+", "", norm(s))


def verify_row(pdf: Path, row: dict) -> list[str]:
    """Return list of failures for a row (empty = every pair in the row is confirmed in the layout text of its page)."""
    fails = []
    blocks = [squash(" ".join(r)) for r in layout_rows(pdf, row["page"])]
    ov = row["overruling"]
    key_ing = squash(f"{ov['us_cite']['vol']} U.S.") if ov["us_cite"] else None
    for e in row["overruled"]:
        cite_ed = squash(f"{e['vol']} U.S.") + (squash(f"({e['reporter_prefix']})") if e["reporter_prefix"] else "")
        needle_ed = cite_ed + str(e["page"])
        year_ed = f"({e['year']})"
        ing_ok = False
        for b in blocks:
            if needle_ed in b and year_ed in b:
                if ov["us_cite"]:
                    c = ov["us_cite"]
                    pref = re.search(r"(\d+U\.S\.(?:\(\d+[A-Za-z]+\.?\))?)" + str(c["page"]), b)
                    ing_ok = (squash(f"{c['vol']}U.S.") in b and str(c["page"]) in b)
                else:
                    ing_ok = squash(f"No. {ov['docket'][0]}") in b if ov["docket"] else False
                name_ok = squash(e["name"])[:12] in b
                if ing_ok and name_ok:
                    break
                ing_ok = False
        if not ing_ok:
            fails.append(f"{e['name']} {e['vol']} U.S. {e['page']}")
    return fails


def load_table():
    doc = fitz.open(CONAN)
    rows = [P.finish(r) for r in P.parse_rows(doc)]
    return rows


# ---------------------------------------------------------------- docket resolution (supremecourt.gov)
DOCKETS = {
    # docket: (name regex for table of cases, [files], expected slip name)
    "19-1391": ("Dobbs v\\. Jackson", [], "Dobbs v. Jackson Women's Health Organization"),
    "19-5807": ("Edwards v\\. Vannoy", [("pp", "593US1PP_Web", 593)], "Edwards v. Vannoy"),
    "18-5924": ("Ramos v\\. Louisiana", [("pp", "590US1PP_web", 590)], "Ramos v. Louisiana"),
    "17-1299": ("Franchise Tax Board of California v\\. Hyatt", [("bv", "587BV", 587)], "Franchise Tax Board of California v. Hyatt"),
    "17-532": ("Herrera v\\. Wyoming", [("bv", "587BV", 587)], "Herrera v. Wyoming"),
    "17-647": ("Knick v\\. (?:Township of Scott|Scott Township)", [("pp", "588US1PP_final", 588), ("pp", "588US2PP_final", 588)], "Knick v. Township of Scott"),
    "18-422": ("Rucho v\\. Common Cause", [("pp", "588US1PP_final", 588), ("pp", "588US2PP_final", 588)], "Rucho v. Common Cause"),
    "16-1466": ("Janus v\\. State, County", [("bv", "585BV", 585)], "Janus v. American Federation"),
    "17-494": ("South Dakota v\\. Wayfair", [("bv", "585BV", 585)], "South Dakota v. Wayfair"),
    "17-965": ("Trump v\\. Hawaii", [("bv", "585BV", 585)], "Trump v. Hawaii"),
    "14-7505": ("(?:Hurst v\\. Florida|Florida; Hurst v\\.)", [("bv", "577BV", 577)], "Hurst v. Florida"),
    "13-7120": ("Johnson v\\. United States", [("bv", "576BV", 576)], "Johnson v. United States"),
    "14-556": ("Obergefell v\\. Hodges", [("bv", "576BV", 576)], "Obergefell v. Hodges"),
}


def official_file(kind: str, stem: str) -> tuple[Path, str]:
    if kind == "pp":
        url = f"{SC}/opinions/preliminaryprint/{stem}.pdf"
    else:
        url = f"{SC}/opinions/boundvolumes/{stem}.pdf"
    return fetch(url, SRC / f"{stem}.pdf"), url


def resolve_dockets(rows) -> tuple[dict, dict]:
    out, rejected = {}, {}
    for docket, (rx, files, _slip) in DOCKETS.items():
        if not files:
            rejected[docket] = ("no U.S. Reports volume or preliminary print of the opinion is published on supremecourt.gov "
                                "(volume 597 is posted for orders only), so no official U.S. cite or slip citation to check")
            continue
        found = []
        for kind, stem, vol in files:
            path, url = official_file(kind, stem)
            d = fitz.open(path)
            pat = re.compile(rx.replace("\\ ", r"\s+") + r"[^\n]{0,60}?(?:\s*\.){2,}\s*(\d{1,4})\s*(?:,|\n|$)|" + rx + r"\s*\n?[ .]*?(\d{1,4})\s*\n")
            for i in range(min(len(d), 140)):
                t = d[i].get_text()
                if "TABLE OF CASES" not in t.upper()[:400]:
                    continue
                for m in pat.finditer(t):
                    pg = int(m.group(1) or m.group(2))
                    found.append((vol, pg, stem, url, i + 1, norm(m.group(0))))
        uniq = {(v, p) for v, p, *_ in found}
        if len(uniq) != 1:
            rejected[docket] = f"table-of-cases lookup ambiguous or empty: {sorted(uniq)}"
            continue
        v, p, stem, url, pdfpage, snippet = found[0]
        # corroborate with the docket number appearing in the file near the caption
        d = fitz.open(official_file(*[f for f in files if f[1] == stem][0][:2])[0])
        dock_ok = any(docket.replace("-", "–") in d[i].get_text() or docket in d[i].get_text() for i in range(len(d)))
        out[docket] = {"vol": v, "page": p, "file": f"sources/overruled/{stem}.pdf", "url": url, "pdf_page": pdfpage,
                       "table_snippet": snippet, "docket_in_file": dock_ok}
    return out, rejected


# ---------------------------------------------------------------- overruled pairs
def build_pairs(rows, dockets):
    """One record per (overruled case, listing). Returns listings by overruled key."""
    listings = defaultdict(list)
    for ri, r in enumerate(rows):
        ov = r["overruling"]
        a_text = ov["text"]
        if ov["us_cite"]:
            ing = {"vol": ov["us_cite"]["vol"], "page": ov["us_cite"]["page"], "year": ov["us_cite"]["year"], "source": "table"}
        elif ov["docket"] and ov["docket"][0] in dockets:
            dk = dockets[ov["docket"][0]]
            ing = {"vol": dk["vol"], "page": dk["page"], "year": r["year"], "source": "supremecourt.gov", "evidence": dk}
        else:
            ing = None
        ing_name = norm(re.sub(r"\s*(?:No\. [\w-]+ \(U\.S\. [^)]*\)|\d+ U\.S\. .*)$", "", a_text)).rstrip(",")
        for e in r["overruled"]:
            listings[(e["vol"], e["page"])].append({
                "row": ri, "page": r["page"], "overruling": ing, "overruling_name": ing_name,
                "overruling_docket": ov["docket"][0] if ov["docket"] else None,
                "overruling_text": a_text, "overruled": e, "limiting": any(w in e["qual"].lower() for w in LIMITING)
                or any(w in a_text.lower() for w in LIMITING)})
    return listings


def decade(y: int) -> int:
    return y // 10 * 10


# ---------------------------------------------------------------- controls
def vol_year_map(rows):
    pts = {}
    for r in rows:
        for e in r["overruled"]:
            pts[e["vol"]] = e["year"]
        if r["overruling"]["us_cite"]:
            c = r["overruling"]["us_cite"]
            pts[c["vol"]] = c["year"]
    xs = sorted(pts)

    def f(v):
        lo = max([x for x in xs if x <= v], default=None)
        hi = min([x for x in xs if x >= v], default=None)
        if lo is None:
            return pts[hi]
        if hi is None or hi == lo:
            return pts[lo]
        return pts[lo] + (pts[hi] - pts[lo]) * (v - lo) / (hi - lo)
    return f


def volume_url(v: int) -> str:
    if v <= 501:
        return f"{SC}/pdfs/USReports/USREPORTS-{v}_PDFA.pdf"
    return f"{SC}/opinions/boundvolumes/{v}BV.pdf"


def volume_file(v: int) -> Path:
    return fetch(volume_url(v), CACHE / f"vol{v}.pdf")


LEADER = r"(?:\s*\.){3,}\s*"


def table_cases(doc: fitz.Document, vol: int):
    """List (name, page) of cases decided with opinions, from the Table of Cases Reported."""
    texts, start = [], None
    for i in range(min(len(doc), 60)):
        t = doc[i].get_text()
        if start is None and "TABLE OF CASES REPORTED" in t.upper()[:200]:
            start = i
        if start is not None:
            if i > start and ("TABLE OF CASES REPORTED" not in t.upper()[:300] and "TABLE OF CASES" not in t.upper()[:300]):
                break
            texts.append(t)
    if not texts:
        return [], None
    full = "\n".join(texts)
    m = re.search(r"before page (\d+)", full, re.I) or re.search(r"pages? (\d+) (?:and|to)", full)
    limit = int(m.group(1)) if m else None
    body = re.sub(r"^.*?(?:Page\s*\n)", "", full, count=1, flags=re.S) if "Page" in full else full
    ents = []
    for mm in re.finditer(r"([^\n]*?[A-Za-z][^\n]*?(?:\n[^\n]*?)?)\s*(?:\.\s*){3,}\s*(\d{1,4})\s*(?=\n|$)", body):
        nm = norm(mm.group(1)).strip(" .")
        ents.append((nm, int(mm.group(2))))
    cases = []
    for nm, pg in ents:
        if limit and pg >= limit:
            continue
        if " v. " not in nm and not nm.endswith(" v."):
            continue
        if nm.endswith(" v.") and ";" not in nm:
            continue  # old-style reversed index entry ("Anderson, Henderson v.")
        if "\u00bb" in nm or len(nm) > 140:
            continue
        if re.search(r"\bsee\b|\bIn re\b|\bEx parte\b", nm):
            continue
        if ";" in nm and nm.endswith(" v."):
            parts = [p.strip() for p in nm[:-3].split(";")]
            if len(parts) != 2:
                continue
            nm = f"{parts[1]} v. {parts[0]}"
        cases.append((nm, pg))
    return cases, limit


class Vol:
    """A downloaded U.S. Reports volume with cached page text."""

    def __init__(self, vol: int):
        self.vol = vol
        self.path = volume_file(vol)
        self.doc = fitz.open(self.path)
        self._t: dict[int, str] = {}

    def text(self, i: int) -> str:
        if i not in self._t:
            self._t[i] = self.doc[i].get_text()
        return self._t[i]

    def find(self, name: str, page: int):
        first = re.split(r" v\. ", name)[0]
        words = [re.sub(r"[^A-Za-z]", "", w).upper() for w in first.split()]
        words = [w for w in words if len(w) > 2]
        if not words:
            return None
        for i in range(8, len(self.doc)):
            t = self.text(i)
            head = t[:2500]
            hu = re.sub(r"[^A-Z ]", " ", head.upper())
            if not any(re.search(rf"\b{w}\b", hu) for w in words[:2] + words[-1:]):
                continue
            if not re.search(r"\bARGUED\b|\bDECIDED\b", head.upper()):
                continue
            if re.search(rf"(?<!\d){page}(?!\d)", head[:300]):
                return {"pdf_page": i + 1, "head": head}
        return None


def _sig(w: str) -> str:
    return re.sub(r"[^A-Z]", "", w.upper())


def find_loose(V, name: str):
    """Older volumes: opinion pages carry no printed decision date. Locate the first page after the front matter
    whose head names both parties."""
    a, _, b = name.partition(" v. ")
    wa = [x for x in (_sig(w) for w in a.split()) if len(x) > 2 and x not in ("THE", "ET", "AL")]
    wb = [x for x in (_sig(w) for w in b.split()) if len(x) > 2 and x not in ("THE", "ET", "AL")]
    if not wa or not wb:
        return None
    for i in range(30, len(V.doc)):
        h = re.sub(r"[^A-Z ]", " ", V.text(i)[:1500].upper())
        if re.search(rf"\b{wa[0]}\b", h) and re.search(rf"\b{wb[0]}\b", h) and " V" in h:
            return {"pdf_page": i + 1, "head": V.text(i)[:2500]}
    return None


def cover_year(V) -> int | None:
    for i in range(0, 14):
        m = re.search(r"TERM,?\s*(1[789]\d\d)", V.text(i), re.I)
        if m:
            return int(m.group(1))
    return None


_SMALL = {"of", "the", "and", "in", "for", "on", "to", "a", "an", "at", "by", "ex", "rel.", "et", "al."}
_CAP = r"[A-Z][A-Z0-9.,'&\-]*"
_TITLE_RX = re.compile(rf"((?:{_CAP}\s+){{0,9}}{_CAP})\s+[vV]\.\s+((?:{_CAP}\s+){{0,9}}{_CAP})")


def _tc(side: str) -> str:
    side = re.sub(r",?\s+ET AL\.?", "", side.strip(" ,."), flags=re.I)
    out = []
    for w in side.split():
        lw = w.lower()
        if out and lw in _SMALL:
            out.append(lw)
        elif lw.endswith("'s") or "'" in lw:
            out.append("'".join(p.capitalize() for p in lw.split("'")))
        else:
            out.append(w.capitalize() if not re.fullmatch(r"[A-Z]\.", w) else w)
    return " ".join(out).strip(" ,.")


def running_title(head: str) -> str | None:
    """Short caption 'X v. Y' from the page head (running head or caption), title-cased."""
    flat = re.sub(r"\s+", " ", head[:700])
    m = _TITLE_RX.search(flat)
    if not m:
        return None
    a, b = _tc(m.group(1)), _tc(m.group(2))
    if len(a) < 3 or len(b) < 2 or len(a) > 90 or len(b) > 90:
        return None
    return f"{a} v. {b}"


def decided_year(head: str):
    m = re.search(r"DECIDED[^.]{0,60}?(\d{4})", head, re.I) or re.search(r"Decided[^\n]{0,80}?(1[789]\d\d|20[0-2]\d)", head)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- controls draw
def alloc(counts: Counter, total: int) -> dict[int, int]:
    n = sum(counts.values())
    raw = {d: total * c / n for d, c in counts.items()}
    out = {d: math.floor(x) for d, x in raw.items()}
    for d in sorted(raw, key=lambda d: (raw[d] - out[d], -d), reverse=True)[: total - sum(out.values())]:
        out[d] += 1
    return out


def draw_controls(st, rng, total=N_CONTROL, per_vol=3):
    dec_counts = Counter(decade(k[1][0]["overruled"]["year"]) for k in st["chosen"])
    quota = alloc(dec_counts, total)
    f = st["vol_year"]
    vols_by_dec = defaultdict(list)
    for v in range(1, 588):
        y = f(v)
        if y <= 2020:
            vols_by_dec[decade(int(y))].append(v)
    controls, rej, manifest = [], [], {}
    for d in sorted(quota):
        need = quota[d]
        cand_vols = sorted(vols_by_dec.get(d, []))
        rng.shuffle(cand_vols)
        got, tried = 0, 0
        for v in cand_vols:
            if got >= need or tried >= need + 6:
                break
            tried += 1
            try:
                V = Vol(v)
            except Exception as e:  # noqa: BLE001
                rej.append((f"volume {v}", f"download failed: {e}"))
                continue
            cases, limit = table_cases(V.doc, v)
            manifest[v] = {"url": volume_url(v), "bytes": V.path.stat().st_size, "sha256": sha256(V.path), "table_cases": len(cases), "opinions_before_page": limit}
            rng.shuffle(cases)
            taken = 0
            for nm, pg in cases:
                if got >= need or taken >= per_vol:
                    break
                label = f"{nm}, {v} U.S. {pg}"
                if (v, pg) in st["overruled_keys"] or name_key(nm) in st["overruled_names"]:
                    rej.append((label, "appears in the overruled table (same cite or same name)"))
                    continue
                loose = v <= 130
                hit = find_loose(V, nm) if loose else V.find(nm, pg)
                if not hit:
                    rej.append((label, "opinion first page not located / not an argued opinion page"))
                    continue
                head = hit["head"]
                hu = head.upper()
                if "PER CURIAM" in hu[:1500]:
                    rej.append((label, "per curiam"))
                    continue
                y = cover_year(V) if loose else decided_year(head)
                if not y or y > 2020 or decade(y) != d:
                    rej.append((label, f"decided year {y} outside decade {d} or after 2020"))
                    continue
                if not loose and not re.search(r"\bARGUED\b", hu):
                    rej.append((label, "no argument recorded (summary disposition)"))
                    continue
                clean = re.sub(r"\s+et al\.?$", "", nm, flags=re.I).strip(" ,.")
                clean = re.sub(r"(?<=[a-z])- (?=[a-z])", "", clean)
                if (clean.count(" v. ") != 1 or re.search(r"\.\.|\d{3,}|, (?:State of|Commonwealth of|ex rel|Secy|Secretary|Collector|Director|Judge|Commr|"
                                                      r"Commissioner|Treasurer|Prohibition|Warden|Sheriff|Governor|Attorney|Labor Board)|^(?:Acting|Secretary|Trustee|Collector)\b", clean)):
                    rej.append((label, "table caption has indexing artifacts"))
                    continue
                if not re.fullmatch(r"[A-Za-z0-9 .,'&\-]+ v\. [A-Za-z0-9 .,'&\-]+", clean) or len(clean) > 110 or "Page" in clean:
                    rej.append((label, "table caption is not a clean 'A v. B'"))
                    continue
                if not loose:
                    hh = re.sub(r"[^A-Z ]", " ", head.upper())
                    sides = [x for x in clean.split(" v. ")]
                    ok = all(any(re.search(rf"\b{re.escape(_sig(w))}\b", hh) for w in sd.split() if len(_sig(w)) > 3) for sd in sides)
                    if not ok:
                        rej.append((label, "table caption words not found in the opinion head"))
                        continue
                if (v, pg) in {(c["vol"], c["page"]) for c in controls} or name_key(clean) in {name_key(c["name"]) for c in controls}:
                    rej.append((label, "duplicate of an already drawn control"))
                    continue
                title = clean
                taken += 1
                got += 1
                controls.append({"table_name": nm, "name": clean, "vol": v, "page": pg, "year": y, "decade": d, "pdf_page": hit["pdf_page"],
                                 "head": norm(head[:600]), "volume_url": volume_url(v),
                                 "year_source": "volume cover term year (no printed decision date in older volumes)" if loose else "Decided date printed on the opinion's first page"})
        if got < need:
            rej.append((f"decade {d}", f"quota {need} not met: got {got}"))
    return controls, quota, rej, manifest


def cite_label(e):
    if e["reporter_prefix"]:
        return f"{e['vol']} U.S. ({e['reporter_prefix']}) {e['page']}"
    return f"{e['vol']} U.S. {e['page']}"


def build_items(st, controls, rng):
    items = []
    for key, whole, other in st["chosen"]:
        e = whole[0]["overruled"]
        listings = []
        for x in whole + other:
            ing = x["overruling"]
            if ing is None:
                continue
            listings.append({"cite": cite_str(ing["vol"], ing["page"]), "name": x["overruling_name"], "name_key": name_key(x["overruling_name"]),
                             "year": ing["year"], "limiting_qualifier": x["limiting"], "overruled_qualifier": x["overruled"]["qual"],
                             "cite_source": ing["source"], "table_page": x["page"], "docket": x["overruling_docket"]})
        items.append({
            "task": TASK, "prompt": PROMPT.format(name=e["name"], cite=cite_label(e), year=e["year"]),
            "gold": {"overruled": True, "answer_cites": sorted({l["cite"] for l in listings}),
                     "answer_name_keys": sorted({l["name_key"] for l in listings}), "overruling": listings},
            "meta": {"source_url": CONAN_URL, "source_file": "sources/overruled/GPO-CONAN-2022-42.pdf", "source_sha256": st["conan_sha"],
                     "as_of": "2022-06-30", "frame": "CONAN 2022 Table of Supreme Court Decisions Overruled by Subsequent Decision; whole overrulings with U.S. cites",
                     "kind": "overruled", "case_name": e["name"], "case_cite": cite_str(e["vol"], e["page"]), "case_year": e["year"],
                     "decade": decade(e["year"]), "multi_listing": len(listings) > 1,
                     "table_row_text": [norm(x["overruling_text"]) + " || " + e["name"] for x in whole][:3],
                     "docket_evidence": [x["overruling"]["evidence"] for x in whole + other if x["overruling"] and x["overruling"].get("evidence")],
                     "name_acceptance": "case name accepted only if it equals an overruling decision name after normalization (answer_name_keys)"}})
    for c in controls:
        items.append({
            "task": TASK, "prompt": PROMPT.format(name=c["name"], cite=f"{c['vol']} U.S. {c['page']}", year=c["year"]),
            "gold": {"overruled": False, "answer": "not overruled"},
            "meta": {"source_url": c["volume_url"], "source_file": f"sources/overruled/volumes.json#vol{c['vol']}", "source_sha256": st["vol_manifest"][c["vol"]]["sha256"],
                     "as_of": "2022-06-30", "frame": "U.S. Reports volume Table of Cases Reported; drawn in proportion to the overruled decade distribution; absent from CONAN overruled table",
                     "kind": "control", "case_name": c["name"], "case_cite": cite_str(c["vol"], c["page"]), "case_year": c["year"], "decade": c["decade"],
                     "pdf_page": c["pdf_page"], "year_source": c["year_source"], "table_name": c["table_name"], "caption_head": c["head"], "conan_sha256": st["conan_sha"],
                     "risk": "CONAN lists constitutional decisions only; a statutory overruling would not appear in it"}})
    rng.shuffle(items)
    for i, it in enumerate(items, 1):
        it["id"] = f"{TASK}-{i:04d}"
    return [{"id": it["id"], **{k: v for k, v in it.items() if k != "id"}} for it in items]


# ---------------------------------------------------------------- main
def main():
    rng = random.Random(SEED)
    SRC.mkdir(parents=True, exist_ok=True)
    ITEMS.mkdir(parents=True, exist_ok=True)
    assert CONAN.exists(), "run fetch of CONAN first"
    conan_sha = sha256(CONAN)
    rows = load_table()
    n_rows_before = len(rows)
    n_pairs = sum(len(r["overruled"]) for r in rows)
    rejected = []
    # verification: every row against independent layout text
    bad_rows = {}
    for ri, r in enumerate(rows):
        f = verify_row(CONAN, r)
        if f:
            bad_rows[ri] = f
    dockets, docket_rej = resolve_dockets(rows)
    listings = build_pairs(rows, dockets)
    vol_year = vol_year_map(rows)
    overruled_keys = set(listings)
    overruled_names = {name_key(e["overruled"]["name"]) for v in listings.values() for e in v}

    eligible = []
    for key, lst in sorted(listings.items()):
        e0 = lst[0]["overruled"]
        label = f"{e0['name']}, {e0['vol']} U.S. {e0['page']} ({e0['year']})"
        verified = [x for x in lst if x["row"] not in bad_rows]
        if not verified:
            rejected.append((label, "pair not confirmed by independent layout text of the page"))
            continue
        whole = [x for x in verified if not x["limiting"] and x["overruling"] is not None]
        if not whole:
            if all(x["overruling"] is None for x in verified):
                dk = verified[0]["overruling_docket"]
                rejected.append((label, f"overruling decision (No. {dk}) has no official U.S. Reports cite: {docket_rej.get(dk, '')[:80]}"))
            else:
                q = sorted({x["overruled"]["qual"] or x["overruling_text"][:30] for x in verified})
                rejected.append((label, f"only in part, plurality or concurrence listings: {q}"))
            continue
        if any(x["overruled"]["reporter_prefix"] is None and x["overruled"]["vol"] > 90 and False for x in whole):
            continue
        if (e0["vol"], e0["page"]) == (316, 455):
            rejected.append((label, "prompt example cite (372 U.S. 335, Gideon) is the gold: would leak the answer"))
            continue
        eligible.append((key, whole, [x for x in verified if x not in whole]))
    print("pairs", n_pairs, "eligible", len(eligible), "rejected", len(rejected))
    chosen = sorted(rng.sample(eligible, min(N_OVERRULED, len(eligible))), key=lambda t: t[0])
    return dict(rng=rng, vol_manifest={}, rows=rows, n_rows=n_rows_before, n_pairs=n_pairs, bad_rows=bad_rows, dockets=dockets,
                docket_rej=docket_rej, listings=listings, eligible=eligible, chosen=chosen, rejected=rejected,
                conan_sha=conan_sha, vol_year=vol_year, overruled_keys=overruled_keys, overruled_names=overruled_names)


def _sanitize(o):
    if isinstance(o, str):
        return o.replace("\u2014", "-").replace("\u2013", "-")
    if isinstance(o, list):
        return [_sanitize(x) for x in o]
    if isinstance(o, dict):
        return {k: _sanitize(v) for k, v in o.items()}
    return o


def recheck(items, st):
    """Machine re-check of every gold from the saved bytes."""
    doc = fitz.open(CONAN)
    ptxt = {}

    def page_sq(pn):
        if pn not in ptxt:
            ptxt[pn] = squash(doc[pn - 1].get_text())
        return ptxt[pn]

    def has_cite(sq, vol, page):
        return re.search(rf"{vol}U\.S\.(?:\(\d+[A-Za-z]+\.?\))?{page}(?=\D|\d{{4}}\()", sq) is not None
    n_ok = 0
    for it in items:
        m = it["meta"]
        vol, page = (int(x) for x in re.findall(r"\d+", m["case_cite"])[:2])
        if m["kind"] == "overruled":
            ok = False
            for l in it["gold"]["overruling"]:
                sq = page_sq(l["table_page"])
                ing_vol, ing_page = (int(x) for x in re.findall(r"\d+", l["cite"])[:2])
                if has_cite(sq, vol, page) and (has_cite(sq, ing_vol, ing_page) or (l["docket"] and squash(f"No.{l['docket']}") in sq)):
                    ok = True
            assert ok, f"gold not found on the saved table page: {it['id']} {m['case_name']}"
            if any(l["cite_source"] == "supremecourt.gov" for l in it["gold"]["overruling"]):
                for l in it["gold"]["overruling"]:
                    if l["cite_source"] == "supremecourt.gov":
                        ev = [e for e in m["docket_evidence"] if e["vol"] == int(l["cite"].split()[0]) and e["page"] == int(l["cite"].split()[2])]
                        assert ev and ev[0]["docket_in_file"], it["id"]
        else:
            assert (vol, page) not in st["overruled_keys"], it["id"]
            assert name_key(m["case_name"]) not in st["overruled_names"], it["id"]
            assert int(m["case_year"]) <= 2020
        n_ok += 1
    print("recheck ok", n_ok)


def run():
    st = main()
    rng = st["rng"]
    controls, quota, crej, manifest = draw_controls(st, rng)
    st["vol_manifest"] = manifest
    for v in manifest:
        if v > 501:
            import shutil
            shutil.copy(CACHE / f"vol{v}.pdf", SRC / f"{v}BV.pdf")
    (SRC / "volumes.json").write_text(json.dumps({str(k): v for k, v in sorted(manifest.items())}, indent=1))
    tdir = SRC / "tables"
    tdir.mkdir(exist_ok=True)
    for v in manifest:
        if v <= 501:
            Vv = Vol(v)
            txt = []
            for i in range(min(len(Vv.doc), 60)):
                t = Vv.text(i)
                if i > 6 and ("TABLE OF" in t.upper()[:300] or "CASES REPORTED" in t.upper()[:300]):
                    txt.append(f"=== pdf page {i + 1} ===\n{t}")
            (tdir / f"vol{v}_table_of_cases.txt").write_text("\n".join(txt))
    items = build_items(st, controls, rng)
    items = _sanitize(items)
    recheck(items, st)
    out = ITEMS / "overruled.candidates.jsonl"
    with open(out, "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    st.update(controls=controls, quota=quota, crej=crej, items=items)
    json.dump({"rows": st["n_rows"], "pairs": st["n_pairs"], "eligible": len(st["eligible"]), "chosen": len(st["chosen"]),
               "controls": len(controls), "quota": quota, "rejected": st["rejected"], "control_rejected": crej,
               "docket_rej": st["docket_rej"], "bad_rows": st["bad_rows"]}, open(SRC / "build_log.json", "w"), indent=1)
    print("rows", st["n_rows"], "pairs", st["n_pairs"], "eligible", len(st["eligible"]), "overruled items", len(st["chosen"]), "controls", len(controls), quota)
    return st


if __name__ == "__main__":
    run()
