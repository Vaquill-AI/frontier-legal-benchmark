"""H5 stateact builder: "which session law amended state section S in year Y" (WA, MN, FL).

Frame: the state's official code site, section history line.
  WA  app.leg.wa.gov/RCW            bracket history (entries after "Prior:" dropped)
  MN  revisor.mn.gov/statutes/cite  "History:" line
  FL  leg.state.fl.us/statutes      "History.-" note
Sections are drawn uniformly (seeded) from each state's official table of contents. A (section, year)
pair is eligible only when the history line has EXACTLY ONE act in that year (years 2000 to 2022).
Gold needs TWO official confirmations: the history line bytes AND the session law bytes naming the
section with an amending verb. Both files are saved under sources/stateact/ with sha256.

Usage:
  .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.stateact crawl WA|MN|FL
  .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.stateact build WA|MN|FL
  .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.stateact assemble
No AI model is called anywhere. Neutral agent only.
"""

from __future__ import annotations

import hashlib
import html as htmllib
import json
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from app.core.user_agent import CORPUS_BOT

SEED = 20261214
YEAR_MIN, YEAR_MAX = 2000, 2022
PER_STATE_TARGET = 60
WA_CHAPTER_LIMIT = 450

ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC_DIR = B / "sources/stateact"
ITEMS = B / "items"
CACHE = Path(
    "cache/r3/stateact"
)

TAIL = (
    "Reply with only a JSON object in this form, and no other text: "
    '{{"answer": "<the session law, for example {example}>"}}. '
    'If you do not know, reply {{"answer": null}}.'
)

_last: dict[str, float] = {}


def fetch(url: str, delay: float = 0.6) -> bytes:
    """One request at a time per host, neutral agent, 4 tries."""
    host = urllib.parse.urlsplit(url).netloc
    last_err: Exception | None = None
    for attempt in range(4):
        wait = delay - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": CORPUS_BOT})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            _last[host] = time.time()
            return data
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (404, 410):
                raise
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed {url}: {last_err}")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def pdf_text(b: bytes) -> str:
    p = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=b, capture_output=True, check=False, timeout=120
    )
    return p.stdout.decode("utf-8", "ignore")


# ---------------------------------------------------------------- history parsing

DROP_HEADING = re.compile(
    r"repealed|expired|expires|effective|decodified|recodified|contingent|null and void|"
    r"renumbered|obsolete|beginning|until|reserved",
    re.I,
)


def acts_by_year(entries: list[dict]) -> dict[int, dict]:
    """entries: [{'year', 'act' (hashable key), 'special' bool}] -> year -> {acts:set, special:bool}."""
    out: dict[int, dict] = {}
    for e in entries:
        d = out.setdefault(e["year"], {"acts": set(), "special": False})
        d["acts"].add(e["act"])
        d["special"] = d["special"] or e["special"]
    return out


def eligible_years(entries: list[dict]) -> list[int]:
    res = []
    for y, d in sorted(acts_by_year(entries).items()):
        if YEAR_MIN <= y <= YEAR_MAX and len(d["acts"]) == 1 and not d["special"]:
            res.append(y)
    return res


WA_ENTRY = re.compile(r"^(\d{4})\s+(?:(\d+)(?:st|nd|rd|th)\s+(sp\.s\.|ex\.s\.)\s+)?c\s+(\d+)\b")


def wa_entries(hist_text: str) -> tuple[list[dict], int]:
    """Entries before 'Prior:' only. Returns (entries, unparsed_count)."""
    main = hist_text.split("Prior:")[0]
    ents, bad = [], 0
    for raw in re.split(r";", main):
        raw = raw.strip(" .[]")
        if not raw:
            continue
        m = WA_ENTRY.match(raw)
        if not m:
            bad += 1
            continue
        y, sp_n, sp_kind, ch = int(m.group(1)), m.group(2), m.group(3), m.group(4)
        ents.append(
            {"year": y, "act": (y, sp_n or "", sp_kind or "", ch), "special": bool(sp_n),
             "cite": raw, "chapter": ch}
        )
    return ents, bad


MN_ENTRY = re.compile(r"^(?:(Ex|\d+Sp)(\d{4})|(\d{4}))\s+c\s+(\d+)\b")


def mn_entries(hist_text: str) -> tuple[list[dict], int]:
    ents, bad = [], 0
    for raw in hist_text.split(";"):
        raw = raw.strip(" .")
        if not raw:
            continue
        m = MN_ENTRY.match(raw)
        if not m:
            bad += 1
            continue
        y = int(m.group(2) or m.group(3))
        sp = m.group(1) or ""
        ents.append({"year": y, "act": (y, sp, m.group(4)), "special": bool(sp), "cite": raw,
                     "chapter": m.group(4)})
    return ents, bad


FL_CH = re.compile(r"ch\.\s*(\d{4})-(\d+)((?:\s*\(?\s*(?:Sp|Special|Ex)[^;,)]*)?)", re.I)


def fl_entries(hist_text: str) -> tuple[list[dict], int]:
    ents, bad = [], 0
    for raw in hist_text.split(";"):
        raw = raw.strip(" .")
        if not raw:
            continue
        ms = list(FL_CH.finditer(raw))
        if not ms:
            if re.search(r"ch\.\s*\d{2}-\d+", raw):
                continue  # pre-2000 two-digit chapter, outside the year window
            bad += 1
            continue
        for m in ms:
            y = int(m.group(1))
            ents.append({"year": y, "act": (y, m.group(2)), "special": bool(m.group(3).strip()),
                         "cite": raw, "chapter": m.group(2)})
    return ents, bad


# ---------------------------------------------------------------- WA

WA_BASE = "https://app.leg.wa.gov/RCW/default.aspx"


def parse_wa_chapter(page: str) -> list[dict]:
    parts = re.split(r"<a name='([^']+)' ></a>", page)
    out = []
    for i in range(1, len(parts) - 1, 2):
        sec, body = parts[i], parts[i + 1]
        if not re.fullmatch(r"\d+[A-Z]?\.\d+[A-Z]?\.\d+[A-Z]?", sec):
            continue
        hs = re.findall(r"<h3>(.*?)</h3>", body, re.S)
        heading = strip_tags(hs[1]) if len(hs) > 1 else ""
        m = re.search(r'<div style="margin-top:15pt;margin-bottom:0pt;">\[(.*?)\]</div>', body, re.S)
        hist = ""
        urls: dict[str, str] = {}
        if m:
            hist = strip_tags(m.group(1))
            main_html = m.group(1).split("Prior:")[0]
            for u, t in re.findall(r"<a href='([^']*)'>([^<]*)</a>", main_html):
                urls[strip_tags(t)] = htmllib.unescape(u)
        out.append({"section": sec, "heading": heading, "history": hist, "urls": urls})
    return out


def crawl_wa() -> None:
    d = CACHE / "wa"
    d.mkdir(parents=True, exist_ok=True)
    top = fetch(WA_BASE).decode("utf-8", "ignore")
    titles = sorted(set(re.findall(r'href="default\.aspx\?Cite=([0-9A-Z]+)"', top)))
    print("WA titles", len(titles), flush=True)
    chapters: list[str] = []
    tf = CACHE / "wa_chapters.json"
    if tf.exists():
        chapters = json.loads(tf.read_text())
    else:
        for t in titles:
            pg = fetch(f"{WA_BASE}?Cite={t}").decode("utf-8", "ignore")
            for c in sorted(set(re.findall(r"cite=(\d+[A-Z]?\.\d+[A-Z]?)'", pg))):
                if c.startswith(t + "."):
                    chapters.append(c)
        chapters = sorted(set(chapters))
        tf.write_text(json.dumps(chapters))
    print("WA chapters", len(chapters), flush=True)
    # The official site is slow (about 4 s per chapter). Draw a seeded uniform random subset of
    # chapters; sections are then drawn uniformly from the sections of those chapters.
    random.Random(f"{SEED}-WA-chapters").shuffle(chapters)
    chapters = chapters[:WA_CHAPTER_LIMIT]
    (CACHE / "wa_chapters_used.json").write_text(json.dumps(chapters))
    for n, c in enumerate(chapters):
        f = d / f"{c}.json"
        if f.exists():
            continue
        try:
            pg = fetch(f"{WA_BASE}?Cite={c}&full=true", 0.4).decode("utf-8", "ignore")
        except urllib.error.HTTPError:
            f.write_text("[]")
            continue
        f.write_text(json.dumps(parse_wa_chapter(pg)))
        if n % 50 == 0:
            print("WA", n, c, flush=True)


# ---------------------------------------------------------------- MN

MN_BASE = "https://www.revisor.mn.gov"


def crawl_mn() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "mn_toc.json"
    if f.exists():
        return
    top = fetch(MN_BASE + "/statutes/").decode("utf-8", "ignore")
    parts = sorted(set(re.findall(r'href="((?:https://www\.revisor\.mn\.gov)?/statutes/part/[^"]+)"', top)))
    print("MN parts", len(parts), flush=True)
    chapters: set[str] = set()
    for p in parts:
        u = p if p.startswith("http") else MN_BASE + p
        pg = fetch(u, 0.4).decode("utf-8", "ignore")
        chapters.update(re.findall(r'href="(?:https://www\.revisor\.mn\.gov)?/statutes/cite/(\d+[A-Z]?)"', pg))
    print("MN chapters", len(chapters), flush=True)
    secs: list[dict] = []
    for n, c in enumerate(sorted(chapters)):
        pg = fetch(f"{MN_BASE}/statutes/cite/{c}", 0.4).decode("utf-8", "ignore")
        for m in re.finditer(
            r'<a href="(?:https://www\.revisor\.mn\.gov)?/statutes/cite/(\d+[A-Z]?\.\d+[A-Z]?)">[^<]*</a>\s*</td>\s*<td>(.*?)</td>', pg, re.S
        ):
            secs.append({"section": m.group(1), "heading": strip_tags(m.group(2))})
        if n % 50 == 0:
            print("MN", n, c, len(secs), flush=True)
    seen, uniq = set(), []
    for s in secs:
        if s["section"] not in seen:
            seen.add(s["section"])
            uniq.append(s)
    f.write_text(json.dumps(uniq))


def parse_mn_section(page: str) -> str:
    m = re.search(r'<div class="history"[^>]*>\s*<h2>History:\s*</h2>(.*?)</div>', page, re.S)
    return strip_tags(m.group(1)) if m else ""


# ---------------------------------------------------------------- FL

FL_BASE = "https://www.leg.state.fl.us/statutes/index.cfm"


def parse_fl_chapter(page: str) -> list[dict]:
    out = []
    for blk in page.split('<div class="Section">')[1:]:
        m = re.search(r'class="SectionNumber">\s*([0-9]+\.[0-9]+[A-Za-z]?)', blk)
        if not m:
            continue
        cm = re.search(r'class="Catchline[^"]*"[^>]*>(.*?)</span>', blk, re.S)
        hm = re.search(r'<span[^>]*class="HistoryText"[^>]*>(.*?)</span>', blk, re.S)
        notes = " ".join(strip_tags(n) for n in re.findall(r'<div class="Note">(.*?)</div>', blk, re.S))
        out.append({"section": m.group(1), "heading": strip_tags(cm.group(1)) if cm else "",
                    "history": strip_tags(hm.group(1)) if hm else "", "notes": notes[:2000]})
    return out


def crawl_fl() -> None:
    d = CACHE / "fl"
    d.mkdir(parents=True, exist_ok=True)
    cf = CACHE / "fl_chapters.json"
    if cf.exists():
        chapters = json.loads(cf.read_text())
    else:
        idx = fetch(f"{FL_BASE}?App_mode=Display_Index&Title_Request=I").decode("utf-8", "ignore")
        titles = sorted(set(re.findall(r"Title_Request=([A-Z]+)", idx)))
        print("FL titles", len(titles), flush=True)
        chapters = []
        for t in titles:
            pg = fetch(f"{FL_BASE}?App_mode=Display_Index&Title_Request={t}", 0.4).decode("utf-8", "ignore")
            for rng, ch in re.findall(r"URL=(\d{4}-\d{4})/(\d{4})/\d{4}ContentsIndex\.html", pg):
                chapters.append([rng, ch])
        chapters = sorted(set(map(tuple, chapters)))
        cf.write_text(json.dumps(chapters))
    print("FL chapters", len(chapters), flush=True)
    for n, (rng, ch) in enumerate(chapters):
        f = d / f"{ch}.json"
        if f.exists():
            continue
        try:
            pg = fetch(f"{FL_BASE}?App_mode=Display_Statute&URL={rng}/{ch}/{ch}.html", 0.4).decode(
                "utf-8", "ignore"
            )
        except urllib.error.HTTPError:
            f.write_text("[]")
            continue
        f.write_text(json.dumps(parse_fl_chapter(pg)))
        if n % 50 == 0:
            print("FL", n, ch, flush=True)


# ---------------------------------------------------------------- frame + build

def load_frame(state: str) -> list[dict]:
    if state == "WA":
        rows = []
        for f in sorted((CACHE / "wa").glob("*.json")):
            rows += json.loads(f.read_text())
        return rows
    if state == "FL":
        rows = []
        for f in sorted((CACHE / "fl").glob("*.json")):
            rows += json.loads(f.read_text())
        return rows
    return json.loads((CACHE / "mn_toc.json").read_text())


def section_url(state: str, sec: str) -> str:
    if state == "WA":
        return f"{WA_BASE}?cite={sec}"
    if state == "MN":
        return f"{MN_BASE}/statutes/cite/{sec}"
    ch = sec.split(".")[0].zfill(4)
    lo = int(ch) // 100 * 100
    return (f"{FL_BASE}?App_mode=Display_Statute&URL={lo:04d}-{lo + 99:04d}/{ch}/Sections/{ch}.{sec.split('.')[1]}.html")


def law_url(state: str, year: int, entry: dict, urls: dict | None) -> str | None:
    if state == "WA":
        u = None
        for k, v in (urls or {}).items():
            if k.startswith(f"{year} c {entry['chapter']} ") and "sp.s." not in k:
                u = v
                break
        return urllib.parse.quote(u, safe=":/?=&%") if u else None
    if state == "MN":
        return f"{MN_BASE}/laws/{year}/0/{entry['chapter']}/"
    return f"https://laws.flrules.org/{year}/{entry['chapter']}"


def law_text(state: str, data: bytes) -> str:
    if state == "MN":
        return strip_tags(data.decode("utf-8", "ignore"))
    return re.sub(r"\s+", " ", pdf_text(data))


def amends(text: str, state: str, sec: str) -> bool:
    if state == "WA":
        pat = rf"RCW\s+{re.escape(sec)}\b"
    elif state == "MN":
        pat = rf"(?<![\d.]){re.escape(sec)}(?![\d])"
    else:
        pat = rf"(?<![\d.]){re.escape(sec)}\b"
    for m in re.finditer(pat, text):
        if re.search(r"amend", text[m.end(): m.end() + 350], re.I):
            return True
    return False


def chapter_marker(text: str, state: str, year: int, ch: str) -> bool:
    if state == "FL":
        return bool(re.search(rf"CHAPTER\s+{year}\s*-\s*{ch}\b", text, re.I))
    if state == "MN":
        return bool(re.search(rf"CHAPTER\s+{ch}\b", text, re.I))
    return bool(re.search(rf"CHAPTER\s+{ch}\b", text, re.I))


def canonical(state: str, year: int, ch: str) -> str:
    if state == "WA":
        return f"Laws of {year}, chapter {ch}"
    if state == "MN":
        return f"{year} Minnesota Session Laws, chapter {ch}"
    return f"Laws of Florida, chapter {year}-{ch}"


EXAMPLE = {"WA": ("Laws of 2009, chapter 12", "Laws of 2013, chapter 41"),
           "MN": ("2009 Minnesota Session Laws, chapter 12", "2013 Minnesota Session Laws, chapter 41"),
           "FL": ("Laws of Florida, chapter 2009-12", "Laws of Florida, chapter 2013-41")}


def make_prompt(state: str, sec: str, year: int, gold: str) -> str:
    ex = EXAMPLE[state][0] if EXAMPLE[state][0] != gold else EXAMPLE[state][1]
    if state == "WA":
        q = f"Which Washington session law amended RCW {sec} in {year}?"
    elif state == "MN":
        q = f"Which Minnesota session law amended Minnesota Statutes section {sec} in {year}?"
    else:
        q = f"Which Florida session law amended section {sec}, Florida Statutes, in {year}?"
    return q + " " + TAIL.format(example=ex)


def build(state: str) -> None:
    rng = random.Random(f"{SEED}-{state}")
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    ITEMS.mkdir(parents=True, exist_ok=True)
    frame = load_frame(state)
    order = list(range(len(frame)))
    rng.shuffle(order)
    class _R(list):
        def append(self, x):  # log every rejection as it happens
            print("REJECT", state, x, flush=True)
            super().append(x)

    rejects: list[dict] = _R()
    stats = {"frame_sections": len(frame), "no_history": 0, "dropped_heading": 0, "no_eligible_year": 0,
             "unparsed_entries": 0, "tried": 0}
    items: list[dict] = []
    for idx in order:
        if len(items) >= PER_STATE_TARGET:
            break
        row = frame[idx]
        sec = row["section"]
        if DROP_HEADING.search(row.get("heading", "")):
            stats["dropped_heading"] += 1
            continue
        urls = row.get("urls")
        try:
            if state == "MN":
                page = fetch(section_url(state, sec)).decode("utf-8", "ignore")
                hist = parse_mn_section(page)
            else:
                hist = row.get("history", "")
        except Exception as e:  # noqa: BLE001
            rejects.append({"section": sec, "reason": f"history fetch failed: {e}"})
            continue
        if not hist:
            stats["no_history"] += 1
            continue
        if state == "FL" and re.search(r"expire|repeal|not effective|reenact", hist + " " + row.get("notes", ""), re.I):
            stats["dropped_heading"] += 1
            continue
        ents, bad = {"WA": wa_entries, "MN": mn_entries, "FL": fl_entries}[state](hist)
        stats["unparsed_entries"] += bad
        years = eligible_years(ents)
        if not years:
            stats["no_eligible_year"] += 1
            continue
        year = rng.choice(years)
        ent = next(e for e in ents if e["year"] == year)
        stats["tried"] += 1
        # confirmation 1: the history line, fetched from the section page
        try:
            hbytes = fetch(section_url(state, sec)).decode("utf-8", "ignore") if state != "MN" else page
        except Exception as e:  # noqa: BLE001
            rejects.append({"section": sec, "year": year, "reason": f"section page fetch failed: {e}"})
            continue
        hbytes_raw = hbytes.encode("utf-8")
        if state == "WA":
            ok1 = f">{ent['cite'].split(',')[0]}<" in hbytes or ent["cite"] in strip_tags(hbytes)
        elif state == "MN":
            ok1 = ent["cite"].split(",")[0] in strip_tags(hbytes)
        else:
            ok1 = ent["cite"] in strip_tags(hbytes)
        if not ok1:
            rejects.append({"section": sec, "year": year, "reason": "history entry not found in saved section page"})
            continue
        # confirmation 2: the session law itself
        lu = law_url(state, year, ent, urls)
        if not lu:
            rejects.append({"section": sec, "year": year, "reason": "no session law url in history"})
            continue
        try:
            lbytes = fetch(lu, 0.8)
        except Exception as e:  # noqa: BLE001
            rejects.append({"section": sec, "year": year, "reason": f"session law fetch failed: {str(e)[:120]}"})
            continue
        ltxt = law_text(state, lbytes)
        if len(ltxt) < 500:
            rejects.append({"section": sec, "year": year, "reason": "session law has no text layer"})
            continue
        if not chapter_marker(ltxt, state, year, ent["chapter"]):
            rejects.append({"section": sec, "year": year, "reason": "chapter marker not in session law text"})
            continue
        if not amends(ltxt, state, sec):
            rejects.append({"section": sec, "year": year, "reason": "session law does not name section with amend verb"})
            continue
        gold = canonical(state, year, ent["chapter"])
        base = f"{state}_{sec}_{year}"
        hfile = SRC_DIR / f"{base}_history.html"
        lfile = SRC_DIR / (f"{base}_law." + ("html" if state == "MN" else "pdf"))
        hfile.write_bytes(hbytes_raw)
        lfile.write_bytes(lbytes)
        items.append({
            "id": "H5_stateact-%s-%04d" % (state, len(items) + 1),
            "task": "H5_stateact",
            "prompt": make_prompt(state, sec, year, gold),
            "gold": {"answer": gold, "state": state, "section": sec, "year": year,
                     "chapter": ent["chapter"] if state != "FL" else f"{year}-{ent['chapter']}"},
            "meta": {
                "source_url": section_url(state, sec),
                "source_file": f"sources/stateact/{hfile.name}",
                "source_sha256": sha(hbytes_raw),
                "second_source_url": lu,
                "second_source_file": f"sources/stateact/{lfile.name}",
                "second_source_sha256": sha(lbytes),
                "as_of": time.strftime("%Y-%m-%d"),
                "frame": f"{state} official code TOC, seeded uniform section draw, year with exactly one act in history",
                "history_line": hist[:600],
                "history_entry": ent["cite"],
            },
        })
        print(state, len(items), sec, year, gold, flush=True)
    (CACHE / f"items_{state}.jsonl").write_text("".join(json.dumps(i) + "\n" for i in items))
    (CACHE / f"report_{state}.json").write_text(json.dumps({"stats": stats, "rejects": rejects, "accepted": len(items)}))


def assemble() -> None:
    lines, rep = [], {}
    for st in ("WA", "MN", "FL"):
        f = CACHE / f"items_{st}.jsonl"
        if f.exists():
            lines += f.read_text().splitlines()
        rf = CACHE / f"report_{st}.json"
        if rf.exists():
            rep[st] = json.loads(rf.read_text())
    (ITEMS / "stateact.candidates.jsonl").write_text("\n".join(lines) + "\n")
    (CACHE / "report_all.json").write_text(json.dumps(rep, indent=1))
    print(len(lines), "items")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "assemble":
        assemble()
    else:
        st = sys.argv[2].upper()
        CACHE.mkdir(parents=True, exist_ok=True)
        {"crawl": {"WA": crawl_wa, "MN": crawl_mn, "FL": crawl_fl}, "build": {s: (lambda s=s: build(s)) for s in ("WA", "MN", "FL")}}[cmd][st]()
