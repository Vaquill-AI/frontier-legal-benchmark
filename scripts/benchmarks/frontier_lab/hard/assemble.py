"""Assemble and lock the hard-to-look-up test (round 3) from the builders' candidate files.

Deterministic: the same candidate files give the same locked files, byte for byte.
No model has seen any question when this runs, and nothing here reads a model answer.

Steps, each a published rule from build_r3/DESIGN.md:
1. Normalize prompts: en and em dashes to hyphens; P_past names each edition by the
   publisher's own label (US Code: 2012 Edition, Supplement III; CFR: the title's
   "Revised as of" date read from the saved GPO bytes).
2. Drop whole question types decided before any model saw a question:
   H9 MSPB disposition questions; H7 controls; H7 cases whose U.S. Reports citation
   appears in the table's introductory pages (pages 1 to 10 of the CONAN PDF).
3. H7 prompts reworded to ask only for the overruling decision.
4. Seeded draw to the target counts, stratified as listed in TARGETS.
5. Seeded 30% secret split within each stratum.
6. Seeded 300-question search sample, proportional by kind, interleaved by kind.
7. Post-training flag: items about events dated 2025 or later.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.assemble
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import random
import re
import subprocess
import zipfile
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
R3 = REPO / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
ITEMS = R3 / "items"
OUT = R3 / "locked"

DRAW_SEED = 20261201
SECRET_SHARE = 0.30
SEARCH_N = 300
CONAN_PDF = R3 / "sources/overruled/GPO-CONAN-2022-42.pdf"
CONAN_INTRO_PAGES = (1, 10)  # the table itself starts on page 11

# (kind file, stratum function, {stratum: count})
TARGETS: dict[str, dict[str, int]] = {
    "publaw": {"all": 150},
    "past": {"usc": 50, "cfr": 50},
    "agency": {"mspb_date": 40, "olc_date": 20, "olc_addressee": 20},
    "overruled": {"all": 80},
    "register": {"WA": 30, "VA": 30, "NY": 30, "MN": 30},
    "stateact": {"WA": 40, "MN": 40, "FL": 40},
    "frdoc": {"all": 100},
}

USC_OLD = re.compile(
    r"the 2015 annual edition of the United States Code published by the Government "
    r"Publishing Office \(laws enacted through January 3rd, 2016\)"
)
USC_NEW = (
    "the United States Code, 2012 Edition, Supplement III, published by the Government "
    "Publishing Office (laws enacted through January 3, 2016)"
)
CFR_OLD = "the 2016 annual edition of the Code of Federal Regulations"
CFR_OLD_TAIL = "as it stood in the 2016 edition"

H7_TAIL = (
    ' Reply with only a JSON object in this form, and no other text: {"answer": "<the U.S. '
    'Reports citation of the overruling decision, for example 372 U.S. 335>"}. If you do not '
    'know, reply {"answer": null}.'
)


def load(kind: str) -> list[dict]:
    path = ITEMS / f"{kind}.candidates.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def dashes(s: str) -> str:
    return s.replace("–", "-").replace("—", "-")


MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _date_key(d: str) -> tuple[int, int, int]:
    m, day, y = re.match(r"(\w+) (\d+), (\d+)", d).groups()  # type: ignore[union-attr]
    return int(y), MONTHS.index(m), int(day)


def cfr_revision_dates() -> dict[int, str]:
    """Each CFR title's "Revised as of" date, the latest one printed in the saved GPO zip."""
    out: dict[int, str] = {}
    for p in sorted((R3 / "sources/past/cfr").glob("old_t*.zip.gz")):
        title = int(re.search(r"old_t(\d+)", p.name).group(1))  # type: ignore[union-attr]
        z = zipfile.ZipFile(io.BytesIO(gzip.decompress(p.read_bytes())))
        dates: set[str] = set()
        for n in z.namelist():
            text = z.read(n).decode("utf-8", "ignore")
            dates |= set(re.findall(r"Revised as of ([A-Z][a-z]+ \d{1,2}, \d{4})", text))
        if not dates:
            raise SystemExit(f"title {title}: no 'Revised as of' date in {p.name}")
        out[title] = max(dates, key=_date_key)
    return out


def conan_intro_cites() -> set[tuple[int, int]]:
    text = subprocess.run(
        [
            "pdftotext",
            "-f",
            str(CONAN_INTRO_PAGES[0]),
            "-l",
            str(CONAN_INTRO_PAGES[1]),
            "-layout",
            str(CONAN_PDF),
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return {(int(a), int(b)) for a, b in re.findall(r"(\d{1,3})\s+U\.\s?S\.\s+(\d{1,4})", text)}


def normalize_past(items: list[dict], revdates: dict[int, str]) -> list[dict]:
    out = []
    for it in items:
        it = json.loads(json.dumps(it))
        m = it["meta"]
        if m["corpus"] == "usc":
            new, n = USC_OLD.subn(USC_NEW, it["prompt"])
            if n != 1:
                raise SystemExit(f"{it['id']}: US Code edition phrase not found once")
            m["edition_label"] = "United States Code, 2012 Edition, Supplement III"
        else:
            t = int(m["title"])
            label = (
                f"the edition of Title {t} of the Code of Federal Regulations revised as of "
                f"{revdates[t]}, published by the Government Publishing Office"
            )
            if it["prompt"].count(CFR_OLD) != 1:
                raise SystemExit(f"{it['id']}: CFR edition phrase not found once")
            new = (
                it["prompt"]
                .replace(CFR_OLD, label)
                .replace(CFR_OLD_TAIL, "as it stood in that edition")
            )
            m["edition_label"] = f"CFR Title {t}, revised as of {revdates[t]}"
        it["prompt"] = new
        out.append(it)
    return out


def normalize_overruled(
    items: list[dict], intro: set[tuple[int, int]]
) -> tuple[list[dict], list[str]]:
    out, excluded = [], []
    for it in items:
        m = it["meta"]
        if m["kind"] != "overruled":
            continue
        vol, page = (int(x) for x in re.match(r"(\d+) U\.S\. (\d+)", m["case_cite"]).groups())  # type: ignore[union-attr]
        if (vol, page) in intro:
            excluded.append(f"{m['case_name']}, {m['case_cite']}")
            continue
        it = json.loads(json.dumps(it))
        it["prompt"] = (
            f"Which later decision of the Supreme Court of the United States overruled "
            f"{m['case_name']}, {m['case_cite']} ({m['case_year']})? Give its U.S. Reports "
            f"citation (volume and page)." + H7_TAIL
        )
        out.append(it)
    return out, excluded


def stratum(kind: str, it: dict) -> str:
    m, g = it["meta"], it["gold"]
    if kind == "past":
        return m["corpus"]
    if kind == "agency":
        body = "olc" if "justice.gov" in m["source_url"] else "mspb"
        return f"{body}_{g['type']}"
    if kind == "register":
        return m["state"]
    if kind == "stateact":
        return g["state"]
    return "all"


def post_training(kind: str, it: dict) -> bool:
    m = it["meta"]
    if kind == "publaw":
        return int(m["year"]) >= 2025
    if kind == "agency":
        return bool(m.get("post_2025"))
    return False


def main() -> None:
    revdates = cfr_revision_dates()
    intro = conan_intro_cites()
    pools: dict[str, list[dict]] = {}
    for kind in TARGETS:
        items = load(kind)
        if kind == "past":
            items = normalize_past(items, revdates)
        if kind == "overruled":
            items, excluded = normalize_overruled(items, intro)
        for it in items:
            it["prompt"] = dashes(it["prompt"])
        pools[kind] = items

    drawn: list[dict] = []
    report: dict = {
        "draw_seed": DRAW_SEED,
        "kinds": {},
        "h7_excluded_intro": excluded,
        "cfr_revised_as_of": {str(k): v for k, v in sorted(revdates.items())},
    }
    for kind, quota in TARGETS.items():
        by: dict[str, list[dict]] = defaultdict(list)
        for it in pools[kind]:
            by[stratum(kind, it)].append(it)
        report["kinds"][kind] = {
            "eligible": {s: len(v) for s, v in sorted(by.items())},
            "drawn": quota,
        }
        for s, n in quota.items():
            pool = sorted(by[s], key=lambda x: x["id"])
            if len(pool) < n:
                raise SystemExit(f"{kind}/{s}: {len(pool)} eligible, {n} wanted")
            rng = random.Random(f"{DRAW_SEED}:draw:{kind}:{s}")
            pick = sorted(rng.sample(pool, n), key=lambda x: x["id"])
            rng2 = random.Random(f"{DRAW_SEED}:secret:{kind}:{s}")
            secret = {x["id"] for x in rng2.sample(pick, round(n * SECRET_SHARE))}
            for it in pick:
                it["split"] = "secret" if it["id"] in secret else "public"
                it["stratum"] = s
                it["post_training"] = post_training(kind, it)
                drawn.append(it)

    # search sample: proportional by kind, interleaved so any prefix covers every kind
    total = len(drawn)
    by_task: dict[str, list[dict]] = defaultdict(list)
    for it in drawn:
        by_task[it["task"]].append(it)
    picks = {}
    for t in sorted(by_task):
        n = round(SEARCH_N * len(by_task[t]) / total)
        rng = random.Random(f"{DRAW_SEED}:search:{t}")
        picks[t] = rng.sample(sorted(by_task[t], key=lambda x: x["id"]), n)
    if sum(len(v) for v in picks.values()) != SEARCH_N:
        raise SystemExit("search sample does not sum to SEARCH_N")
    order: list[str] = []
    longest = max(len(v) for v in picks.values())
    for i in range(longest):
        for t in sorted(picks):
            if i < len(picks[t]):
                order.append(picks[t][i]["id"])

    OUT.mkdir(exist_ok=True)
    drawn.sort(key=lambda x: (x["task"], x["id"]))
    full = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in drawn)
    run = "".join(
        json.dumps({"id": x["id"], "task": x["task"], "prompt": x["prompt"]}, ensure_ascii=False)
        + "\n"
        for x in drawn
    )
    public = "".join(
        json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n"
        for x in drawn
        if x["split"] == "public"
    )
    (OUT / "items_all.jsonl").write_text(full)  # holds the secret items: never publish
    (OUT / "run_items.jsonl").write_text(
        run
    )  # what the runner sends: never publish (secret prompts)
    (OUT / "items_public.jsonl").write_text(public)
    (OUT / "search_ids.txt").write_text("\n".join(order) + "\n")
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for x in drawn:
        counts[x["task"]][x["split"]] += 1
        counts[x["task"]]["post_training"] += int(x["post_training"])
    report["counts"] = {t: dict(v) for t, v in sorted(counts.items())}
    report["total"] = total
    report["search_sample"] = {t: len(v) for t, v in sorted(picks.items())}
    (OUT / "assembly_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )
    for f in ("items_all.jsonl", "run_items.jsonl", "items_public.jsonl", "search_ids.txt"):
        print(f, hashlib.sha256((OUT / f).read_bytes()).hexdigest())
    print(
        json.dumps(
            {
                "total": total,
                "counts": report["counts"],
                "search": report["search_sample"],
                "h7_excluded": excluded,
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
