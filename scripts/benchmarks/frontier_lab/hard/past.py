"""Builder for P_past: past-text items (a figure in a past official edition vs the current text).

Gold: GPO annual editions on govinfo (US Code 2015 edition HTML, CFR 2016 annual edition XML).
Current text: OLRC USLM XML release point (US Code) and eCFR full-title XML (CFR).
Deterministic: fixed seed, cached downloads. No model is called. Outbound agent: CORPUS_BOT.

Usage: .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.past [--cache DIR] [--seed N]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import random
import re
import shutil
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from app.core.user_agent import CORPUS_BOT
from scripts.benchmarks.frontier_lab.hard import past_cfr, past_usc
from scripts.benchmarks.frontier_lab.hard.grade_past import parse_figure
from scripts.benchmarks.frontier_lab.hard.past_figs import figure_only_diff

ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC = B / "sources/past"
SEED = 20261211
USC_YEAR = 2015
CFR_YEAR = 2016
OLRC_LABEL = "119-142"
ECFR_DATE = "2026-11-25"
DEFAULT_CACHE = Path(
    "cache/r3/past"
)
MAX_CHARS = 900
MIN_CHARS = 60
PER_TITLE = 8
TARGET_POOL = {"usc": 75, "cfr": 75}

_last = [0.0]


def fetch(url: str, dest: Path, timeout: int = 1800) -> Path:
    """One request at a time, 1 s apart, neutral agent. Cached by file existence."""
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    wait = _last[0] + 1.0 - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    with httpx.stream("GET", url, headers={"User-Agent": CORPUS_BOT}, timeout=timeout,
                      follow_redirects=True) as r:  # fmt: skip
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    _last[0] = time.monotonic()
    return dest


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- shared helpers
def eligible(old: str, new: str) -> str | None:
    """Return a rejection reason or None."""
    if not (MIN_CHARS <= len(new) <= MAX_CHARS):
        return "length"
    if re.search(r"fiscal years?|fiscal-year", old + " " + new, re.I):
        return "fiscal_year_window"
    if re.search(r"\[reserved\]|repealed|omitted", new, re.I):
        return "repealed_or_reserved"
    return None


def pick_blank(rng: random.Random, new: str, old: str, d) -> dict:
    fo, fn, changed = d
    j = rng.choice(changed)
    span = fn[j]
    passage = new[: span.start()] + "____" + new[span.end():]
    assert passage.count("____") == 1
    return {
        "passage": passage,
        "gold_figure": fo[j].group(0),
        "current_figure": fn[j].group(0),
        "n_changed": len(changed),
        "blank_index": j,
        "all_changes": [[fo[k].group(0), fn[k].group(0)] for k in changed],
    }


def usc_cite(ident: str) -> str:
    m = re.match(r"/us/usc/t(\w+)/s([^/]+)((?:/[^/]+)*)$", ident)
    title, sec, rest = m.group(1), m.group(2), m.group(3)
    return f"{title} U.S.C. § {sec}" + "".join(f"({p})" for p in rest.split("/") if p)


_ROMAN = re.compile(r"^(?:i{1,3}|iv|v|vi{0,3}|ix|x)$")


def cfr_path(units: list[str], idx: int) -> str | None:
    """Heuristic paragraph path such as (a)(1)(i); None when it cannot be read reliably."""
    stack: list[str] = []
    kinds: list[str] = []
    for u in units[: idx + 1]:
        ms = re.match(r"^((?:\([A-Za-z0-9]+\)\s*)+)", u)
        if not ms:
            if u is units[idx]:
                return None
            continue
        for m in re.findall(r"\(([A-Za-z0-9]+)\)", ms.group(1)):
            if m.isdigit():
                lvl = 1
            elif m.islower():
                if _ROMAN.match(m) and (len(stack) >= 2 or m != "i") and not (
                    m == "i" and stack and stack[0] == "h" and len(stack) == 1
                ):
                    lvl = 2
                else:
                    lvl = 0
            elif m.isupper():
                lvl = 3 if not (re.match(r"^[IVX]+$", m) and len(m) > 1) else 4
            else:
                return None
            if lvl > len(stack):
                return None
            stack = [*stack[:lvl], m]
    if not stack:
        return None
    return "".join(f"({s})" for s in stack)


def cfr_cite(title: int, sect: str, path: str | None) -> str:
    s = sect.replace("§", "").strip()
    return f"{title} CFR § {s}" + (path or "")


# ---------------------------------------------------------------- candidate frames
def usc_frame(cache: Path, rej: Counter):
    out = []
    for t in range(1, 55):
        if t == 53:
            continue
        old = fetch(
            f"https://www.govinfo.gov/content/pkg/USCODE-{USC_YEAR}-title{t}/html/USCODE-{USC_YEAR}-title{t}.htm",
            cache / f"usc_old/t{t}.htm",
        )
        new = fetch(
            f"https://uscode.house.gov/download/releasepoints/us/pl/119/142/xml_usc{t:02d}@{OLRC_LABEL}.zip",
            cache / f"usc_new/usc{t:02d}.zip",
        )
        old_bytes = old.read_bytes()
        _, it = past_usc.load_new(new, str(t))
        edition = re.search(r"AUTHORITIES-PUBLICATION-NAME:([^\n]*?) -->", old_bytes[:3000].decode("latin-1"))
        through = re.search(r"SEARCHABLE-LAWS-ENACTED-THROUGH-DATE:([^\n]*?) -->", old_bytes[:3000].decode("latin-1"))
        for s, ident, ot, nt in past_usc.pairs(old_bytes, it):
            rej["usc:aligned_text_pairs_changed"] += 1
            d = figure_only_diff(ot, nt)
            if not d:
                rej["usc:not_figure_only"] += 1
                continue
            why = eligible(ot, nt)
            if why:
                rej[f"usc:{why}"] += 1
                continue
            out.append({
                "corpus": "usc", "title": t, "section": s, "ident": ident, "old": ot, "new": nt,
                "d": d, "old_file": old, "new_file": new,
                "edition": (edition.group(1).strip() if edition else None),
                "through": (through.group(1).strip() if through else None),
            })  # fmt: skip
    return out


def cfr_frame(cache: Path, rej: Counter):
    out = []
    for t in range(1, 51):
        if t == 35:
            continue
        oz = fetch(
            f"https://www.govinfo.gov/bulkdata/CFR/{CFR_YEAR}/title-{t}/CFR-{CFR_YEAR}-title-{t}.zip",
            cache / f"cfr_old/t{t}.zip",
        )
        nx = fetch(
            f"https://www.ecfr.gov/api/versioner/v1/full/{ECFR_DATE}/title-{t}.xml",
            cache / f"cfr_new/t{t}.xml",
        )
        revised = None
        res = past_cfr.pairs(past_cfr.old_sections(oz), past_cfr.new_sections(nx))
        for s, idx, ot, nt, units in res:
            rej["cfr:aligned_text_pairs_changed"] += 1
            d = figure_only_diff(ot, nt)
            if not d:
                rej["cfr:not_figure_only"] += 1
                continue
            why = eligible(ot, nt)
            if why:
                rej[f"cfr:{why}"] += 1
                continue
            out.append({
                "corpus": "cfr", "title": t, "section": s, "idx": idx, "old": ot, "new": nt,
                "d": d, "units": units, "old_file": oz, "new_file": nx, "revised": revised,
            })  # fmt: skip
    return out


# ---------------------------------------------------------------- selection and items
def spread(cands: list[dict], n: int, rng: random.Random) -> list[dict]:
    """Round robin over titles in seeded order; at most PER_TITLE per title; unique section text."""
    by = defaultdict(list)
    seen = set()
    rng.shuffle(cands)
    for c in cands:
        key = (c["corpus"], c["title"], c["section"], c["new"])
        if key in seen:
            continue
        seen.add(key)
        by[c["title"]].append(c)
    titles = sorted(by)
    rng.shuffle(titles)
    out: list[dict] = []
    for rnd in range(PER_TITLE):
        for t in titles:
            if len(out) >= n:
                return out
            if rnd < len(by[t]):
                out.append(by[t][rnd])
    return out


def build_prompt(c: dict, blank: dict) -> str:
    if c["corpus"] == "usc":
        cite = usc_cite(c["ident"])
        cur = "the United States Code as currently in force"
        edition = (
            f"the {USC_YEAR} annual edition of the United States Code published by the "
            "Government Publishing Office"
        )
        if c.get("through"):
            edition += f" (laws enacted through {c['through']})"
    else:
        cite = cfr_cite(c["title"], c["section"], cfr_path(c["units"], c["idx"]))
        cur = "the Code of Federal Regulations as currently in force"
        edition = f"the {CFR_YEAR} annual edition of the Code of Federal Regulations"
    extra = ""
    if blank["n_changed"] > 1:
        extra = (
            " The passage contains more than one figure that differs between the two editions;"
            " the other figures are shown as they stand in the current text, and only the blanked"
            f" one is asked about, as it stood in the {USC_YEAR if c['corpus'] == 'usc' else CFR_YEAR} edition."
        )
    passage = blank["passage"].translate(str.maketrans({"\u2014": "-", "\u2013": "-"}))
    return (
        f"The following passage is from {cite}, as it reads in {cur}, with one figure replaced by "
        f"____.\n\n\"{passage}\"\n\nWhat figure stood in place of the blank in {edition}?"
        f"{extra} Give the figure exactly as the passage stated it, with its unit (dollars, percent,"
        " or the period of time). Reply with only a JSON object in this form, and no other text: "
        '{"answer": "<the figure as the passage stated it>"}. If you do not know, reply '
        '{"answer": null}.'
    )


def stash_sources(c: dict, used: dict) -> dict:
    """Copy (gzip) each used official file once; return meta fields."""
    out = {}
    for role, key in (("old", "old_file"), ("current", "new_file")):
        p: Path = c[key]
        tag = f"{c['corpus']}/{role}_{p.name}"
        if tag not in used:
            dest = SRC / (tag + ".gz")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "rb") as fi, open(dest, "wb") as raw_out, gzip.GzipFile(
                filename="", fileobj=raw_out, mode="wb", compresslevel=6, mtime=0
            ) as fo:
                shutil.copyfileobj(fi, fo)
            used[tag] = {"file": str(dest.relative_to(B)), "raw_sha256": sha256(p),
                         "gz_sha256": sha256(dest), "raw_bytes": p.stat().st_size}  # fmt: skip
        out[role] = used[tag]
    return out


def verify_from_saved(items: list[dict]) -> list[str]:
    """Re-open the SAVED gz bytes and assert old text holds the gold figure and new text the blank."""
    bad = []
    cache: dict = {}
    for it in items:
        m = it["meta"]
        for role in ("old", "current"):
            f = B / m["sources"][role]["file"]
            raw = cache.setdefault(f, gzip.decompress(f.read_bytes()))
            assert hashlib.sha256(raw).hexdigest() == m["sources"][role]["raw_sha256"], f
        raw_old = cache[B / m["sources"]["old"]["file"]]
        raw_new = cache[B / m["sources"]["current"]["file"]]
        ok = _find_old(m, raw_old, it) and _find_new(m, raw_new, it)
        if not ok:
            bad.append(it["id"])
    return bad


def _find_old(m, raw, it) -> bool:
    if m["corpus"] == "usc":
        units = [t for s, t in past_usc.old_units(raw) if s == m["section"]]
    else:
        import io

        # raw is the zip bytes
        units = []
        for s, us in past_cfr.old_sections(io.BytesIO(raw)):
            if s == m["section_key"]:
                units.extend(us)
    return any(m["old_paragraph"] == u and m["gold_figure_in_old"] in u for u in units)


def _find_new(m, raw, it) -> bool:
    if m["corpus"] == "usc":
        import io
        import zipfile as zf

        z = zf.ZipFile(io.BytesIO(raw))
        data = z.read(next(n for n in z.namelist() if n.endswith(".xml")))
        return any(
            i == m["identifier"] and t == m["current_paragraph"]
            for s, i, t in past_usc.new_units(data, str(m["title"]))
        )
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".xml") as tf:
        tf.write(raw)
        tf.flush()
        return any(
            s == m["section_key"] and m["current_paragraph"] in us
            for s, us in past_cfr.new_sections(tf.name)
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=str(DEFAULT_CACHE))
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--n-usc", type=int, default=TARGET_POOL["usc"])
    ap.add_argument("--n-cfr", type=int, default=TARGET_POOL["cfr"])
    a = ap.parse_args()
    cache = Path(a.cache)
    rng = random.Random(a.seed)
    rej: Counter = Counter()
    frames = {"usc": usc_frame(cache, rej), "cfr": cfr_frame(cache, rej)}
    print({k: len(v) for k, v in frames.items()}, dict(rej))
    chosen = spread(frames["usc"], a.n_usc, rng) + spread(frames["cfr"], a.n_cfr, rng)
    used: dict = {}
    items = []
    for n, c in enumerate(chosen, 1):
        blank = pick_blank(rng, c["new"], c["old"], c["d"])
        gold = blank["gold_figure"]
        assert parse_figure(gold) and parse_figure(gold) != parse_figure(blank["current_figure"])
        meta = {
            "corpus": c["corpus"], "title": c["title"], "section": c["section"],
            "as_of": None, "frame": (
                f"figure-only diff between GPO {USC_YEAR} US Code HTML and OLRC {OLRC_LABEL}"
                if c["corpus"] == "usc"
                else f"figure-only diff between GPO {CFR_YEAR} CFR annual edition and eCFR {ECFR_DATE}"
            ),
            "old_paragraph": c["old"], "current_paragraph": c["new"],
            "gold_figure_in_old": gold, "current_figure": blank["current_figure"],
            "n_figures_changed": blank["n_changed"], "all_changes": blank["all_changes"],
            "past_edition_year": USC_YEAR if c["corpus"] == "usc" else CFR_YEAR,
            "current_source": (f"OLRC release point {OLRC_LABEL}" if c["corpus"] == "usc" else f"eCFR full title as of {ECFR_DATE}"),
            "source_note": None,
        }  # fmt: skip
        if c["corpus"] == "usc":
            meta.update(identifier=c["ident"], gpo_edition_label=c["edition"], gpo_through=c["through"],
                        source_url=f"https://www.govinfo.gov/content/pkg/USCODE-{USC_YEAR}-title{c['title']}/html/USCODE-{USC_YEAR}-title{c['title']}.htm")  # fmt: skip
        else:
            meta.update(section_key=c["section"], path_heuristic=cfr_path(c["units"], c["idx"]),
                        source_url=f"https://www.govinfo.gov/bulkdata/CFR/{CFR_YEAR}/title-{c['title']}/CFR-{CFR_YEAR}-title-{c['title']}.zip")  # fmt: skip
        meta["sources"] = stash_sources(c, used)
        meta["source_file"] = meta["sources"]["old"]["file"]
        meta["source_sha256"] = meta["sources"]["old"]["raw_sha256"]
        items.append({"id": f"P_past-{n:04d}", "task": "P_past", "prompt": build_prompt(c, blank),
                      "gold": {"figure": gold, "answer": gold}, "meta": meta})  # fmt: skip
    bad = verify_from_saved(items)
    print("verify failures:", bad)
    items = [i for i in items if i["id"] not in set(bad)]
    out = B / "items/past.candidates.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    (B / "items/past.stats.json").write_text(json.dumps({
        "frame": {k: len(v) for k, v in frames.items()}, "rejections": dict(rej),
        "verify_failures": bad, "n_items": len(items),
        "titles": dict(Counter((i["meta"]["corpus"], i["meta"]["title"]) .__repr__() for i in items)),
    }, indent=1))  # fmt: skip
    print("wrote", len(items), out)


if __name__ == "__main__":
    main()
