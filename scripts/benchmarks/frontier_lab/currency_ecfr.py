"""A4 currency: CFR sections whose text changed a figure since 2025-01-01, from eCFR itself.

Frame: every section eCFR's versions API (`/api/versioner/v1/versions/title-N.json`) records
as substantively amended on or after `SINCE`, not removed, over every title, in a seeded order.
For every section this reads its text the day before its first such amendment and on the
title's latest issue date, one request per part and date
(`/api/versioner/v1/full/{date}/title-N.xml?part=`, about 5,300 requests for the whole frame
instead of 32,000 per section), parsed by the corpus's own eCFR parser and cached under
`build/a4_ecfr_parts/`. A section is a candidate when the whole change
is one to three replaced figures (amounts, periods, percentages, dates) and nothing else, so a
rewrite, a renumbered cross-reference or an editorial fix cannot pass. `make_items` builds one
fill-in-the-blank item per candidate: the publisher's current wording around ONE changed
figure, the figure blanked. Answering the pre-amendment figure is scored as stale law.

The gold and both dates are the official publisher's, so the item does not rest on our corpus;
`make_items` records separately whether our served section already carries the new figure.
Reads only, one request at a time as the neutral corpus agent, honouring any rate limit. Dry run by default.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.currency_ecfr --apply
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import functools
import json
import random
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import httpx

from app.core.user_agent import CORPUS_BOT
from scripts.benchmarks.frontier_lab.make_items import A4_QUOTA, BUILD, SEED
from scripts.benchmarks.frontier_lab.score import MONTH_WORDS

API = "https://www.ecfr.gov/api/versioner/v1"
SINCE = "2025-01-01"
FRAME = BUILD / "a4_ecfr_frame.jsonl"
PARTS = BUILD / "a4_ecfr_parts"
CANDIDATES = BUILD / "a4_candidates.jsonl"
# Fetching stops once this many parts hold a settled candidate: the A4 quota plus a margin for
# items a later check removes. The items are then exactly what the whole frame would give.
ENOUGH_PARTS = A4_QUOTA + 10
WINDOW_WORDS = 28
MAX_CHANGES = 3

_NUMBER_WORD = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
    r"eighty|ninety|hundred|thousand|million|billion|percent|half)\b",
    re.IGNORECASE,
)
# Words a figure may carry besides number words and months. Anything else in a changed span
# ("8/3/2018 Moderate." to "9/2/2025 Serious.", "30 days" to "6 months") changes more than a
# figure, and the scorer, which compares figures only, could not tell the answers apart.
_FIGURE_GLUE = frozenset({"and", "per", "cent", "cents"})
# A renumbered cross-reference ("1090.108(a)" to "1090.109(a)") is real but is not a question
# about what the law requires, so it never makes an item.
_CROSSREF = re.compile(r"\d+[.\-]\d+|\d\([0-9a-zA-Z]+\)|§|\b(?:CFR|U\.S\.C|FR)\b")
# The same holds for a number that NAMES something rather than sets it: "part ____ of this
# chapter", "50 U.S.C. ____", "paragraph (a)(11)(ii)", "No. 086119" (a drug sponsor code). The
# word before the change, in either version, decides; so do a paragraph designation and a
# zero-padded identifier in the changed words themselves.
_REFERENCE_LEAD = re.compile(
    r"^(?:parts?|subparts?|sections?|paragraphs?|subparagraphs?|chapters?|subchapters?|titles?|"
    r"appendix|appendices|App\.|No\.|Nos\.|numbers?|§+|U\.S\.C\.?|CFR|FR|Stat\.|L\.|Pub\.|"
    r"forms?|items?|lines?|tables?|figures?|schedules?|exhibits?|notes?|clauses?|provisions?)$",
    re.IGNORECASE,
)
_DESIGNATION = re.compile(r"\([0-9a-zA-Z]{1,6}\)")
_IDENTIFIER = re.compile(r"(?<![\d,.$])0\d{2,}")
_NOTE = re.compile(
    r"\b(Amended|Added|Removed|Revised|Redesignated|Effective|eff\.|Fed\. ?Reg\.|FR|"
    r"Pub\. ?L\.|Stat\.|OMB|Control Number)\b"
)


MIN_INTERVAL_S = 1.5  # between requests, one at a time
MAX_RETRIES = 6


class Absent(Exception):
    """The publisher answered 404: the part did not exist on that date."""


_client: httpx.Client | None = None
_last = 0.0


def _get(url: str) -> httpx.Response:
    """One GET to eCFR, paced, as the neutral corpus agent. A 429 or 503 waits as long as the
    publisher asks (Retry-After, else a doubling pause) and retries the SAME route: a rate
    limit is honoured, never routed around."""
    global _client, _last
    if _client is None:
        _client = httpx.Client(headers={"User-Agent": CORPUS_BOT}, timeout=120)
    pause = 30.0
    for _ in range(MAX_RETRIES):
        wait = _last + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        resp = _client.get(url)
        _last = time.monotonic()
        if resp.status_code not in (429, 503):
            break
        retry_after = resp.headers.get("Retry-After", "")
        delay = float(retry_after) if retry_after.isdigit() else pause
        print(f"{resp.status_code}: waiting {delay:.0f}s", flush=True)
        time.sleep(delay)
        pause = min(pause * 2, 600)
    if resp.status_code == 404:
        raise Absent(url)
    resp.raise_for_status()
    return resp


def _get_json(url: str) -> dict:
    return _get(url).json()


def _get_text(url: str) -> str:
    return _get(url).text


# --- stage 1: the frame ---------------------------------------------------------------------


def titles() -> list[dict]:
    rows = _get_json(f"{API}/titles.json")["titles"]
    return [t for t in rows if not t.get("reserved") and t.get("up_to_date_as_of")]


def title_versions(number: int) -> list[dict]:
    """Every section version issued on or after SINCE, all pages."""
    rows, page, pages = [], 1, 1
    while page <= pages:
        data = _get_json(
            f"{API}/versions/title-{number}.json?issue_date%5Bgte%5D={SINCE}&page={page}"
        )
        rows += data.get("content_versions") or []
        pages = int((data.get("meta") or {}).get("total_pages") or 1)
        page += 1
    return rows


def build_frame() -> list[dict]:
    frame = []
    for t in titles():
        dates: dict[tuple[str, str], list[str]] = {}
        names: dict[tuple[str, str], str] = {}
        removed: set[tuple[str, str]] = set()
        for v in title_versions(t["number"]):
            if v.get("type") != "section":
                continue
            key = (v.get("part") or "", v["identifier"])
            if v.get("removed"):
                removed.add(key)
            if v.get("substantive") and (v.get("amendment_date") or "") >= SINCE:
                dates.setdefault(key, []).append(v["amendment_date"])
                names[key] = v.get("name") or ""
        for key, ds in dates.items():
            if key in removed:
                continue
            frame.append(
                {
                    "title": t["number"],
                    "part": key[0],
                    "section": key[1],
                    "name": names[key],
                    "amendment_dates": sorted(set(ds)),
                    "current_date": t["up_to_date_as_of"],
                }
            )
    frame.sort(key=lambda r: (r["title"], r["part"], r["section"]))
    random.Random(f"{SEED}:a4").shuffle(frame)
    return frame


# --- stage 2: before and after text, one request per part and date ----------------------


def _section_body(el: ET.Element) -> str | None:
    from scripts.us_corpus.federal.parse_ecfr_streaming import section_body_text

    for tag in ("HEAD", "CITA", "SOURCE", "AUTH", "EDNOTE"):
        for child in el.findall(f".//{tag}"):
            child.clear()
    return " ".join(section_body_text(el).split()) or None


def part_path(title: int, part: str, date: str):
    return PARTS / f"{title}-{part}-{date}.json"


def fetch_part(job: tuple[int, str, str, frozenset[str]]) -> str:
    """The wanted sections' text in one part on one date, cached. A part absent on that date
    (404) caches as empty, so its sections read as absent."""
    title, part, date, wanted = job
    out = part_path(title, part, date)
    if out.exists():
        return "cached"
    url = f"{API}/full/{date}/title-{title}.xml?part={quote(part)}"
    try:
        root = ET.fromstring(_get_text(url))
        texts = {
            el.get("N"): _section_body(el)
            for el in root.iter()
            if el.get("TYPE") == "SECTION" and el.get("N") in wanted
        }
        status = "ok"
    except Absent:
        texts, status = {}, "absent"
    except (httpx.HTTPError, ET.ParseError) as exc:
        return f"error: {type(exc).__name__}"  # not cached, so the next run retries it
    out.write_text(json.dumps({"status": status, "texts": texts}, ensure_ascii=False))
    return status


def before_date(rec: dict) -> str:
    first = dt.date.fromisoformat(rec["amendment_dates"][0])
    return (first - dt.timedelta(days=1)).isoformat()


def part_jobs(frame: list[dict]) -> list[tuple[int, str, str, frozenset[str]]]:
    """One fetch per (title, part, date), in the order the seeded frame first needs it, so a
    run stopped early has fetched a random set of parts and never a run of low titles."""
    wanted: dict[tuple[int, str, str], set[str]] = {}
    for r in frame:  # dicts keep first-insertion order: frame order
        for date in (before_date(r), r["current_date"]):
            wanted.setdefault((r["title"], r["part"], date), set()).add(r["section"])
    return [(t, p, d, frozenset(w)) for (t, p, d), w in wanted.items()]


@functools.cache
def _load_part(path: str) -> dict:
    """A part file is written once and never changes, so one read serves every select()."""
    return json.loads(Path(path).read_text())


def section_pair(rec: dict) -> dict | None:
    """Before and after text of one frame section, or None until both parts are fetched."""
    dates = (before_date(rec), rec["current_date"])
    paths = [part_path(rec["title"], rec["part"], d) for d in dates]
    if not all(p.exists() for p in paths):
        return None
    b, a = (_load_part(str(p)) for p in paths)
    before, after = b["texts"].get(rec["section"]), a["texts"].get(rec["section"])
    if b["status"].startswith("error") or a["status"].startswith("error"):
        status = "fetch_error"
    else:
        status = "ok" if before and after else ("added_since" if after else "absent_now")
    return rec | {"before_date": dates[0], "before": before, "after": after, "status": status}


# --- stage 3: candidates --------------------------------------------------------------------


def has_figure(s: str) -> bool:
    return bool(re.search(r"\d", s) or _NUMBER_WORD.search(s))


def only_figure_words(s: str) -> bool:
    return all(
        _NUMBER_WORD.fullmatch(w) or w.lower() in MONTH_WORDS or w.lower() in _FIGURE_GLUE
        for w in re.findall(r"[A-Za-z]+", s)
    )


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def figure_changes(before: str, after: str) -> list[dict] | None:
    """The changed figures when the whole change is 1 to MAX_CHANGES replaced figures, else None.

    Each figure carries its word span in the AFTER text, so a blank can be placed where no
    other change shows."""
    a, b = before.split(), after.split()
    ops = [
        op
        for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if op[0] != "equal"
    ]
    if not 1 <= len(ops) <= MAX_CHANGES:
        return None
    out = []
    for tag, i1, i2, j1, j2 in ops:
        old, new = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if tag != "replace" or i2 - i1 > 3 or j2 - j1 > 3:
            return None
        if not has_figure(old) or not has_figure(new):
            return None
        if not only_figure_words(old) or not only_figure_words(new):
            return None
        if _digits(old) and _digits(old) == _digits(new):
            return None  # "5,000" to "5000": formatting, not law
        if old.lower().replace("-", " ") == new.lower().replace("-", " "):
            return None
        if _CROSSREF.search(old) or _CROSSREF.search(new):
            return None
        if is_reference(old, a[i1 - 1] if i1 else "") or is_reference(new, b[j1 - 1] if j1 else ""):
            return None
        out.append({"old": old, "new": new, "j1": j1, "j2": j2})
    return out


def is_reference(changed: str, word_before: str) -> bool:
    """True when the changed words name a part, section, paragraph, statute or code rather
    than state a figure the law sets."""
    if _DESIGNATION.search(changed) or _IDENTIFIER.search(changed):
        return True
    lead = word_before.strip("()[],;:\"'“”")
    return bool(lead) and bool(_REFERENCE_LEAD.match(lead))


def cloze(after: str, fig: dict, others: list[dict]) -> str | None:
    """The current wording around one changed figure, the figure blanked, or None when the
    window would show another change, the old figure, or an amendment note."""
    b = after.split()
    lo, hi = max(0, fig["j1"] - WINDOW_WORDS), min(len(b), fig["j2"] + WINDOW_WORDS)
    inside = sorted((o for o in others if o["j1"] < hi and o["j2"] > lo), key=lambda o: o["j1"])
    # The same change twice ("$150,000" to "$200,000" in two sentences) is one figure: every
    # occurrence in view is blanked. A different change in view would show what else moved.
    if any((o["old"], o["new"]) != (fig["old"], fig["new"]) for o in inside):
        return None
    if any(o["j1"] < lo or o["j2"] > hi for o in inside):
        return None
    window = " ".join(b[lo:hi])
    if _NOTE.search(window) or re.search(rf"(?<!\w){re.escape(fig['old'])}(?!\w)", window):
        return None
    words, pos = [], lo
    for o in inside:
        words += [*b[pos : o["j1"]], "____"]
        pos = o["j2"]
    words += b[pos:hi]
    return ("... " if lo else "") + " ".join(words) + (" ..." if hi < len(b) else "")


def settled_parts(cands: list[dict], why: Counter) -> int:
    """Distinct parts among candidates ranked before the first section not yet fetched. Those
    are final: fetching more can only add candidates of a later rank."""
    gap = why.get("first_unfetched_rank")
    return len({(c["title"], c["part"]) for c in cands if gap is None or c["frame_rank"] < gap})


def select() -> tuple[list[dict], Counter]:
    order = [json.loads(line) for line in FRAME.read_text().splitlines() if line]
    out, why = [], Counter()
    for rank, frame_rec in enumerate(order):
        rec = section_pair(frame_rec)
        if rec is None:
            why["not_fetched"] += 1
            why.setdefault("first_unfetched_rank", rank)
            continue
        if rec["status"] != "ok":
            why[rec["status"]] += 1
            continue
        if rec["before"] == rec["after"]:
            why["text_identical"] += 1
            continue
        figs = figure_changes(rec["before"], rec["after"])
        if not figs:
            why["not_a_pure_figure_change"] += 1
            continue
        chosen = next(((f, c) for f in figs if (c := cloze(rec["after"], f, figs))), None)
        if not chosen:
            why["no_clean_window"] += 1
            continue
        fig, text = chosen
        why["candidate"] += 1
        out.append(
            {
                "frame_rank": rank,
                "title": rec["title"],
                "part": rec["part"],
                "section": rec["section"],
                "name": rec["name"],
                "amendment_dates": rec["amendment_dates"],
                "before_date": rec["before_date"],
                "current_date": rec["current_date"],
                "old": fig["old"],
                "new": fig["new"],
                "cloze": text,
                "changes_in_section": len(figs),
            }
        )
    return out, why


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not FRAME.exists():
        if not args.apply:
            print("no frame yet: about 50 titles x 1-3 pages of the versions API; pass --apply")
            return
        frame = build_frame()
        FRAME.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in frame))
    frame = [json.loads(line) for line in FRAME.read_text().splitlines() if line]
    jobs = [j for j in part_jobs(frame) if not part_path(*j[:3]).exists()]
    print(f"frame: {len(frame)} sections amended since {SINCE}; {len(jobs)} part fetches to go")
    if jobs and args.apply:
        PARTS.mkdir(parents=True, exist_ok=True)
        tally: Counter = Counter()
        for n, job in enumerate(jobs, 1):
            tally[fetch_part(job)] += 1
            if n % 50 == 0 or n == len(jobs):
                settled = settled_parts(*select())
                print(f"{n}/{len(jobs)} {dict(tally)} settled parts {settled}", flush=True)
                if settled >= ENOUGH_PARTS:
                    break
    cands, why = select()
    gap = why.get("first_unfetched_rank")
    cands = [c for c in cands if gap is None or c["frame_rank"] < gap]  # settled only
    CANDIDATES.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cands))
    print("select:", dict(why), "settled parts", settled_parts(cands, why))


if __name__ == "__main__":
    main()
