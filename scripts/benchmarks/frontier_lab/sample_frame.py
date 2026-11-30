"""Stage 1 of the frontier-lab legal benchmark: the sampling frame and the seeded draw.

The frame is every US primary-law section that US courts cited in an opinion from 2015 on
and that our resolver maps to one section, taken from the citation census of the
CourtListener mirror (`data/citation_census/citations_resolved.jsonl.gz`, built 2026-10-10).
Courts, not we, decide what is in the frame, which is the point: the benchmark asks about
the law courts actually cite.

The draw is seeded and stratified, with fixed quotas per corpus type, half drawn with
probability proportional to how often courts cite the section ("court_weighted") and half
uniformly among sections cited at least 5 times ("long_tail"). No model is run on anything
here, and nothing is selected or dropped by a model's answer.

Offline only: reads local files, makes no network call.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.sample_frame
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
from collections import Counter, defaultdict

from scripts.benchmarks.frontier_lab.paths import BUILD, IS_ROUND2, REPO
from scripts.benchmarks.frontier_lab.paths import SEED as DEFAULT_SEED

CENSUS = REPO / "data" / "citation_census" / "citations_resolved.jsonl.gz"
OUT_DIR = BUILD

SEED = DEFAULT_SEED
MIN_LAST_YEAR = 2015
LONG_TAIL_MIN_CITES = 5

# Candidates per corpus type. Oversampled about 1.6x the items that need a section,
# because stage 2 drops sections with no served text, repealed sections and bodies too
# long to quote.
QUOTAS = {
    "Statute": 300,
    "Regulation": 90,
    "Court Rule": 90,
    "Constitution": 70,
}


# Round 2: a per-jurisdiction floor. Every jurisdiction other than the federal "US" gets
# FLOOR_PER_JURISDICTION candidates, split across corpus types as FLOOR_TYPE_SHARE says (a
# type a jurisdiction lacks hands its share to Statute, then to the other types), half
# court-weighted and half long-tail within a type. Federal gets FEDERAL_QUOTAS. State
# regulations are in the frame from round 1; the type quotas just never reached them.
FLOOR_PER_JURISDICTION = 30
FLOOR_TYPE_SHARE = {"Statute": 14, "Regulation": 8, "Court Rule": 4, "Constitution": 4}
FEDERAL_QUOTAS = {"Statute": 150, "Regulation": 130, "Court Rule": 60, "Constitution": 30}


def load_frame() -> dict[str, dict]:
    """One entry per act_id: type, jurisdiction, total occurrences, the court forms."""
    frame: dict[str, dict] = {}
    with gzip.open(CENSUS, "rt", encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            if row.get("resolver_status") != "resolved" or not row.get("act_id"):
                continue
            if not row.get("strong") or row.get("type") not in QUOTAS:
                continue
            if (row.get("last_year") or 0) < MIN_LAST_YEAR:
                continue
            entry = frame.setdefault(
                row["act_id"],
                {
                    "act_id": row["act_id"],
                    "type": row["type"],
                    "jurisdiction": row.get("jurisdiction"),
                    "occurrences": 0,
                    "forms": [],
                },
            )
            entry["occurrences"] += int(row.get("occurrences") or 0)
            entry["forms"].append((int(row.get("occurrences") or 0), row["citation"]))
    for entry in frame.values():
        entry["forms"].sort(reverse=True)
        entry["court_form"] = entry["forms"][0][1]
        entry["forms"] = [f for _, f in entry["forms"][:5]]
    return frame


def weighted_without_replacement(rng: random.Random, items: list[dict], k: int) -> list[dict]:
    """Efraimidis-Spirakis: key = u ** (1 / w), keep the k largest keys."""
    keyed = [(rng.random() ** (1.0 / max(it["occurrences"], 1)), it["act_id"], it) for it in items]
    keyed.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [it for _, _, it in keyed[:k]]


def draw(frame: dict[str, dict], seed: int) -> list[dict]:
    rng = random.Random(seed)
    by_type: dict[str, list[dict]] = defaultdict(list)
    for entry in sorted(frame.values(), key=lambda e: e["act_id"]):
        by_type[entry["type"]].append(entry)

    out: list[dict] = []
    for ctype, quota in QUOTAS.items():
        pool = by_type[ctype]
        n_weighted = quota // 2
        weighted = weighted_without_replacement(rng, pool, n_weighted)
        taken = {e["act_id"] for e in weighted}
        tail_pool = [
            e for e in pool if e["occurrences"] >= LONG_TAIL_MIN_CITES and e["act_id"] not in taken
        ]
        tail = rng.sample(tail_pool, quota - n_weighted)
        for stratum, picked in (("court_weighted", weighted), ("long_tail", tail)):
            for e in picked:
                out.append({**e, "stratum": stratum})
    rng.shuffle(out)
    for n, e in enumerate(out):
        e["candidate_rank"] = n
    return out


def _draw_type(rng: random.Random, pool: list[dict], quota: int) -> list[dict]:
    """`quota` entries from one pool, half court-weighted, half long-tail (as `draw`)."""
    quota = min(quota, len(pool))
    n_weighted = quota // 2
    weighted = weighted_without_replacement(rng, pool, n_weighted)
    taken = {e["act_id"] for e in weighted}
    tail_pool = [
        e for e in pool if e["occurrences"] >= LONG_TAIL_MIN_CITES and e["act_id"] not in taken
    ]
    tail = rng.sample(tail_pool, min(quota - n_weighted, len(tail_pool)))
    out = [{**e, "stratum": "court_weighted"} for e in weighted]
    out += [{**e, "stratum": "long_tail"} for e in tail]
    # Short of long-tail sections (small jurisdiction): top up with the rest, still seeded.
    short = quota - len(out)
    if short > 0:
        used = {e["act_id"] for e in out}
        rest = [e for e in pool if e["act_id"] not in used]
        out += [{**e, "stratum": "long_tail"} for e in rng.sample(rest, min(short, len(rest)))]
    return out


def draw_round2(frame: dict[str, dict], seed: int) -> list[dict]:
    """A floor of candidates per jurisdiction, plus the federal quotas. Offline and seeded."""
    rng = random.Random(seed)
    cell: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for entry in sorted(frame.values(), key=lambda e: e["act_id"]):
        if entry["jurisdiction"]:
            cell[(entry["jurisdiction"], entry["type"])].append(entry)
    out: list[dict] = []
    for juris in sorted({j for j, _ in cell}):
        if juris == "US":
            quotas = dict(FEDERAL_QUOTAS)
        else:
            quotas = dict(FLOOR_TYPE_SHARE)
            # A type the jurisdiction cannot fill hands the shortfall to Statute, then the rest.
            for t in ("Regulation", "Court Rule", "Constitution"):
                have = len(cell.get((juris, t), []))
                if have < quotas[t]:
                    quotas["Statute"] += quotas[t] - have
                    quotas[t] = have
            quotas["Statute"] = min(quotas["Statute"], len(cell.get((juris, "Statute"), [])))
            gap = FLOOR_PER_JURISDICTION - sum(quotas.values())
            for t in ("Regulation", "Court Rule", "Constitution"):
                room = len(cell.get((juris, t), [])) - quotas[t]
                add = max(0, min(gap, room))
                quotas[t] += add
                gap -= add
        for ctype, quota in quotas.items():
            out += _draw_type(rng, cell.get((juris, ctype), []), quota)
    rng.shuffle(out)
    for n, e in enumerate(out):
        e["candidate_rank"] = n
    return out


def topup(
    frame: dict[str, dict], existing: list[dict], juris: list[str], n: int, seed: int
) -> list[dict]:
    """Round 2 top-up: `n` more candidates per named jurisdiction, never an act_id already
    drawn, appended after the existing ranks so no earlier candidate moves. Used when the
    stage 3 report shows a jurisdiction under the floor because its draw fell to withholding
    or missing text, not because the draw was small."""
    rng = random.Random(f"{seed}:topup")
    have = {c["act_id"] for c in existing}
    out: list[dict] = []
    for j in juris:
        pool = [
            e
            for e in sorted(frame.values(), key=lambda e: e["act_id"])
            if (e["jurisdiction"] or "").upper() == j.upper() and e["act_id"] not in have
        ]
        by_type: dict[str, list[dict]] = defaultdict(list)
        for e in pool:
            by_type[e["type"]].append(e)
        picked: list[dict] = []
        types = [t for t in QUOTAS if by_type[t]]
        while types and len(picked) < n:
            for t in list(types):
                if not by_type[t]:
                    types.remove(t)
                    continue
                e = by_type[t].pop(rng.randrange(len(by_type[t])))
                picked.append({**e, "stratum": "long_tail"})
                if len(picked) >= n:
                    break
        out += picked
    rng.shuffle(out)
    for k, e in enumerate(out):
        e["candidate_rank"] = len(existing) + k
    return out


def summarize(frame: dict[str, dict], cands: list[dict], seed: int) -> dict:
    return {
        "seed": seed,
        "source": str(CENSUS.relative_to(REPO)),
        "rules": {
            "resolver_status": "resolved",
            "strong": True,
            "min_last_year": MIN_LAST_YEAR,
            "long_tail_min_cites": LONG_TAIL_MIN_CITES,
            "types": list(QUOTAS),
        },
        "frame_sections": len(frame),
        "frame_by_type": dict(Counter(e["type"] for e in frame.values())),
        "frame_jurisdictions": len({e["jurisdiction"] for e in frame.values()}),
        "frame_occurrences": sum(e["occurrences"] for e in frame.values()),
        "candidates": len(cands),
        "candidates_by_type_stratum": {
            f"{t}|{s}": n
            for (t, s), n in sorted(Counter((c["type"], c["stratum"]) for c in cands).items())
        },
        "candidates_federal": sum(1 for c in cands if c["jurisdiction"] == "US"),
        "candidate_jurisdictions": len({c["jurisdiction"] for c in cands}),
        "candidates_by_jurisdiction": dict(
            sorted(Counter(c["jurisdiction"] for c in cands).items())
        ),
        "round2_floor": IS_ROUND2,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--topup", nargs="*", help="round 2: append candidates for these jurisdictions")
    ap.add_argument("--topup-n", type=int, default=30)
    args = ap.parse_args()

    frame = load_frame()
    if args.topup:
        path = OUT_DIR / "candidates.jsonl"
        existing = [json.loads(line) for line in path.read_text().splitlines() if line]
        extra = topup(frame, existing, args.topup, args.topup_n, args.seed)
        with open(path, "a", encoding="utf-8") as fh:
            for c in extra:
                fh.write(json.dumps(c, ensure_ascii=False) + "\n")
        print(f"appended {len(extra)} candidates for {args.topup}")
        return
    cands = draw_round2(frame, args.seed) if IS_ROUND2 else draw(frame, args.seed)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "candidates.jsonl", "w", encoding="utf-8") as fh:
        for c in cands:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    summary = summarize(frame, cands, args.seed)
    (OUT_DIR / "frame_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
