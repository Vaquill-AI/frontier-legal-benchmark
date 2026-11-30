"""The one file a later round runs: its statute items and its case-law items together.

`make_items` writes `items.jsonl` and `caselaw_items` writes `caselaw_items.jsonl`; the runner
reads `run_items.jsonl`, this concatenation, so one sha256 pins everything the models are
asked. Case-law items get the same held-out flag as the statute items (a hash of the item id).

    FRONTIER_BUILD=build_r2 FRONTIER_SEED=20261130 \
        .venv/bin/python -m scripts.benchmarks.frontier_lab.run_items
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter

from scripts.benchmarks.frontier_lab.make_items import is_private
from scripts.benchmarks.frontier_lab.paths import BUILD, IS_ROUND2


def build_run_items() -> list[dict]:
    statutes = [json.loads(x) for x in (BUILD / "items.jsonl").read_text().splitlines() if x]
    cases = [json.loads(x) for x in (BUILD / "caselaw_items.jsonl").read_text().splitlines() if x]
    rows = statutes + [{**c, "private": is_private(c["id"])} for c in cases]
    ids = Counter(r["id"] for r in rows)
    dupes = [i for i, n in ids.items() if n > 1]
    if dupes:
        raise SystemExit(f"duplicate item ids: {dupes[:5]}")
    bad = [r["id"] for r in rows if not r.get("prompt") or not r.get("task") or "gold" not in r]
    if bad:
        raise SystemExit(f"items without prompt, task or gold: {bad[:5]}")
    return rows


def main() -> None:
    if not IS_ROUND2:
        raise SystemExit("round 1 runs build/items.jsonl as frozen; set FRONTIER_BUILD")
    rows = build_run_items()
    out = BUILD / "run_items.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(
        json.dumps(
            {
                "items": len(rows),
                "private": sum(1 for r in rows if r.get("private")),
                "by_task": dict(sorted(Counter(r["task"] for r in rows).items())),
                "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
