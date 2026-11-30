"""The frontier-lab US legal benchmark as an inspect_ai task: generation only.

Every item is one user message (the item's prompt), with no system prompt and the model's
own defaults. Verdicts are not computed here: `score.py` scores the extracted responses
offline against a frozen oracle cache, so anyone can recompute every verdict from the
published logs without calling a model again.

    inspect eval runner/task.py --model anthropic/claude-haiku-5-5 -T ids=pilot_ids.txt
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import generate

BENCH = Path(__file__).resolve().parents[4] / "docs/benchmarks/frontier-lab-legal-benchmark"
# The build to run, as in `scripts/benchmarks/frontier_lab/paths.py` (this runner has its own
# venv and does not import the app's packages): unset is the frozen round 1, `build/`. A later
# round runs `run_items.jsonl`, its statute items and its case-law items in one file.
_RAW_BUILD = os.environ.get("FRONTIER_BUILD")
BUILD = (
    BENCH / "build"
    if not _RAW_BUILD
    else (Path(_RAW_BUILD) if Path(_RAW_BUILD).is_absolute() else BENCH / _RAW_BUILD)
)
ROUND1 = BUILD.resolve() == (BENCH / "build").resolve()
ITEMS = BUILD / ("items.jsonl" if ROUND1 else "run_items.jsonl")


def load_items(path: str | Path = ITEMS, ids: list[str] | None = None) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line]
    if ids is None:
        return rows
    wanted = set(ids)
    rows = [r for r in rows if r["id"] in wanted]
    missing = wanted - {r["id"] for r in rows}
    if missing:
        raise ValueError(f"{len(missing)} ids are not in {path}, e.g. {sorted(missing)[:3]}")
    return rows


@task
def frontier_lab_legal(items: str = str(ITEMS), ids: str | None = None) -> Task:
    """`ids`: a file of item ids, one per line (the pilot subset); all items when omitted."""
    rows = load_items(items, Path(ids).read_text().split() if ids else None)
    return Task(
        dataset=MemoryDataset(
            [Sample(id=r["id"], input=r["prompt"], metadata={"task": r["task"]}) for r in rows],
            name="frontier_lab_legal",
        ),
        solver=generate(),
        metadata={
            "items_file": Path(items).name,
            "items_sha256": hashlib.sha256(Path(items).read_bytes()).hexdigest(),
            "n_items": len(rows),
        },
    )
