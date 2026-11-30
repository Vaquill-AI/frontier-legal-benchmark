"""Extra view, added after the test: right minus wrong on the statute questions.

The official statute score counts "I don't know" the same as a wrong answer.
This view gives +1 for a right answer, -1 for a wrong one and 0 for "I don't know",
so a model that declines when unsure is not treated like one that guesses wrong.

It is NOT part of the plan locked before the test. It is reported beside the official
result, never in place of it.

Rules:
- Right: outcome PASS.
- "I don't know": outcome ABSTAIN.
- No usable answer (cut off, filtered, wrong format): FORMAT_ERROR, NO_RESPONSE. Counted 0.
- Wrong: every other outcome (FAIL, UNRESOLVED, UNRESOLVED_NOT_HELD), that is, an answer
  that was given and graded not right.
- Each question's value is its average over the three passes. Each kind of question is the
  average of its questions, and the result is the average of the six kinds, each counted
  equally, exactly like the official statute score. Shown out of 100 (range -100 to 100).
- Range: 10,000 bootstrap re-draws of the questions within each kind, seed 20261114.

Usage:
    python scripts/benchmarks/frontier_lab/right_minus_wrong.py results/scored/verdicts.public.jsonl
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict

STATUTE = ["A1_locate", "A2_quote", "A3_pinpoint", "A4_currency", "A5_verify", "C_status"]
ZERO = {"ABSTAIN", "FORMAT_ERROR", "NO_RESPONSE"}
RESAMPLES = 10_000
SEED = 20261114


def value(outcome: str) -> int:
    if outcome == "PASS":
        return 1
    if outcome in ZERO:
        return 0
    return -1


def load(path: str) -> dict[str, dict[str, dict[str, float]]]:
    """model -> task -> item id -> mean value over passes."""
    acc: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        if row["task"] not in STATUTE:
            continue
        acc[(row["model"], row["task"], row["id"])].append(value(row["outcome"]))
    out: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for (model, task, item), vals in acc.items():
        out[model][task][item] = sum(vals) / len(vals)
    return out


def score(per_task: dict[str, list[float]]) -> float:
    return sum(sum(v) / len(v) for v in per_task.values()) / len(per_task)


def main(path: str) -> None:
    data = load(path)
    models = sorted(data)
    items = {t: sorted(data[models[0]][t]) for t in STATUTE}
    rng = random.Random(SEED)
    draws: dict[str, list[float]] = {m: [] for m in models}
    for _ in range(RESAMPLES):
        picks = {t: [rng.choice(items[t]) for _ in items[t]] for t in STATUTE}
        for m in models:
            draws[m].append(score({t: [data[m][t][i] for i in picks[t]] for t in STATUTE}))
    result = {}
    for m in models:
        point = score({t: list(data[m][t].values()) for t in STATUTE})
        d = sorted(draws[m])
        result[m] = {
            "right_minus_wrong": round(point * 100, 1),
            "range95": [round(d[int(0.025 * RESAMPLES)] * 100, 1), round(d[int(0.975 * RESAMPLES) - 1] * 100, 1)],
        }
    pairs = {}
    for i, a in enumerate(models):
        for b in models[i + 1 :]:
            diffs = sorted(x - y for x, y in zip(draws[a], draws[b], strict=True))
            pairs[f"{a} vs {b}"] = {
                "gap": round((result[a]["right_minus_wrong"] - result[b]["right_minus_wrong"]), 1),
                "range95": [round(diffs[int(0.025 * RESAMPLES)] * 100, 1), round(diffs[int(0.975 * RESAMPLES) - 1] * 100, 1)],
            }
    print(json.dumps({"models": result, "pairs": pairs}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
