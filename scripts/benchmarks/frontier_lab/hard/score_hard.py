"""Score a run of the hard-to-look-up test (round 3). Fixed rules, no model grades anything.

Each answer is parsed with the same JSON reader as the first test (`score.parse_answer`) and
graded by its kind's own module (`grade_<kind>.grade`), which returns PASS, FAIL, ABSTAIN or
FORMAT_ERROR. A request that errored is ERROR. Only PASS counts as right.

Score: each kind's percent right, averaged over the seven kinds with equal weight. The range
is a 95% bootstrap interval over questions (resampled within each kind, seeded). Also reported:
public against secret, and the items about events from 2025 on, separately.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.score_hard RUN_DIR [RUN_DIR ...]
"""

from __future__ import annotations

import argparse
import importlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from scripts.benchmarks.frontier_lab.score import parse_answer

REPO = Path(__file__).resolve().parents[4]
LOCKED = REPO / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3/locked"
BOOT_SEED = 20261201
BOOT_N = 2000

GRADERS = {
    "P_past": "grade_past",
    "H3_publaw": "grade_publaw",
    "H4_frdoc": "grade_frdoc",
    "H5_stateact": "grade_stateact",
    "H6_register": "grade_register",
    "H7_overruled": "grade_overruled",
    "H9_agency": "grade_agency",
}


def grader(task: str):  # type: ignore[no-untyped-def]
    return importlib.import_module(f"scripts.benchmarks.frontier_lab.hard.{GRADERS[task]}").grade


def grade_row(item: dict, row: dict) -> str:
    if row.get("error"):
        return "ERROR"
    return grader(item["task"])(item, parse_answer(row.get("completion")))


def load_items(path: Path = LOCKED / "items_all.jsonl") -> dict[str, dict]:
    return {r["id"]: r for r in map(json.loads, path.read_text().splitlines()) if r}


def score_model(items: dict[str, dict], graded: list[tuple[str, str]]) -> dict:
    """`graded`: (item id, outcome) for every answer of one model, all passes."""
    by_kind: dict[str, list[int]] = defaultdict(list)
    outcomes: Counter = Counter()
    split: dict[str, list[int]] = defaultdict(list)
    for iid, out in graded:
        it = items[iid]
        ok = int(out == "PASS")
        by_kind[it["task"]].append(ok)
        outcomes[out] += 1
        split["secret" if it["split"] == "secret" else "public"].append(ok)
        split["post_training" if it["post_training"] else "before_2025"].append(ok)
    kinds = {k: 100 * sum(v) / len(v) for k, v in sorted(by_kind.items())}
    headline = sum(kinds.values()) / len(kinds)
    rng = random.Random(BOOT_SEED)
    boots = []
    for _ in range(BOOT_N):
        means = [sum(rng.choices(v, k=len(v))) / len(v) for v in by_kind.values()]
        boots.append(100 * sum(means) / len(means))
    boots.sort()
    return {
        "score": round(headline, 1),
        "range": [round(boots[int(0.025 * BOOT_N)], 1), round(boots[int(0.975 * BOOT_N) - 1], 1)],
        "by_kind": {k: round(v, 1) for k, v in kinds.items()},
        "outcomes": dict(outcomes),
        "answers": sum(outcomes.values()),
        "split_pct_right": {k: round(100 * sum(v) / len(v), 1) for k, v in sorted(split.items())},
        "split_n": {k: len(v) for k, v in sorted(split.items())},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+")
    ap.add_argument("--out", help="write per-answer grades and the summary here")
    args = ap.parse_args()
    items = load_items()
    per_model: dict[str, list[tuple[str, str]]] = defaultdict(list)
    rows_out = []
    for d in args.run_dirs:
        for line in (Path(d) / "responses.jsonl").read_text().splitlines():
            if not line:
                continue
            row = json.loads(line)
            out = grade_row(items[row["id"]], row)
            per_model[row["model"]].append((row["id"], out))
            rows_out.append(
                {"id": row["id"], "epoch": row.get("epoch"), "model": row["model"], "outcome": out}
            )
    summary = {m: score_model(items, g) for m, g in sorted(per_model.items())}
    print(json.dumps(summary, indent=1))
    if args.out:
        o = Path(args.out)
        o.mkdir(parents=True, exist_ok=True)
        (o / "grades.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_out))
        (o / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
