"""Search-enabled sample of the frontier-lab legal benchmark.

Run after the main test and not part of its plan. It asks a seeded sample of the questions
again with each company's own web search turned on, to see how much search changes the
scores. Nothing here changes the closed-book result.

Design, fixed before any call:
- Sample order: 11 questions per kind, drawn with SAMPLE_SEED, interleaved by kind so any
  prefix covers every kind evenly. The published run used the first 67 of the 99.
- One pass, live API (not batch, because of the tool loops), the three flagship models,
  each company's built-in web search through inspect_ai's `web_search()` (internal
  providers only), default settings, max_tokens 16,000.
- Prompts as in the main test, except K1's "Answer from what you know, without searching."
  sentence is removed.
- No domain is blocked for any model (not every company supports blocking, and blocking
  for one only would be unequal).
- Staged in slices so spending can be checked between them.

    python scripts/benchmarks/frontier_lab/runner/search_sample.py --first 9
    python scripts/benchmarks/frontier_lab/runner/search_sample.py --slice 9:27 --run <dir>
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as R  # noqa: E402
from task import ITEMS, load_items  # noqa: E402

SAMPLE_SEED = 20261201
PER_TASK = 11
SPEND_CAP_USD = 35.0
K1_NO_SEARCH = " Answer from what you know, without searching."
FLAGSHIPS = [m for m in R.MODELS if m.tier == "flagship"]
OUT_ROOT = ITEMS.parent / "runs"


def sample_items() -> list[dict]:
    rows = load_items()
    rng = random.Random(SAMPLE_SEED)
    by_task: dict[str, list[dict]] = {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(r)
    picked: list[list[dict]] = []
    for t in sorted(by_task):
        pool = sorted(by_task[t], key=lambda r: r["id"])
        picked.append(rng.sample(pool, PER_TASK))
    # Interleave by task so any prefix covers every task evenly.
    order = [lst[i] for i in range(PER_TASK) for lst in picked]
    out = []
    for r in order:
        r = dict(r)
        if r["task"] == "K1_exists":
            if K1_NO_SEARCH not in r["prompt"]:
                raise SystemExit(f"{r['id']}: K1 prompt changed; refusing")
            r["prompt"] = r["prompt"].replace(K1_NO_SEARCH, "")
        out.append(r)
    return out


def build_task(items_path: Path, ids: list[str]):  # type: ignore[no-untyped-def]
    from inspect_ai import Task
    from inspect_ai.dataset import MemoryDataset, Sample
    from inspect_ai.solver import generate, use_tools
    from inspect_ai.tool import web_search

    rows = load_items(items_path, ids)
    return Task(
        dataset=MemoryDataset(
            [Sample(id=r["id"], input=r["prompt"], metadata={"task": r["task"]}) for r in rows],
            name="frontier_lab_legal_search_sample",
        ),
        solver=[use_tools(web_search(["openai", "anthropic", "gemini"])), generate()],
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--first", type=int, help="new run: the first N sampled items")
    g.add_argument("--slice", help="existing run: sampled items START:END (sample order)")
    ap.add_argument("--run", help="existing run directory (for --slice)")
    ap.add_argument("--models", nargs="*", help="labs or model names (default: all three)")
    args = ap.parse_args()
    models = [m for m in FLAGSHIPS if not args.models or m.lab in args.models or m.name in args.models]

    items = sample_items()
    if args.first:
        run_dir = OUT_ROOT / f"search-sample-{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}"
        run_dir.mkdir(parents=True)
        (run_dir / "sample_items.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items)
        )
        ids = [r["id"] for r in items[: args.first]]
    else:
        run_dir = Path(args.run).resolve()
        a, b = (int(x) for x in args.slice.split(":"))
        ids = [r["id"] for r in items[a:b]]
    items_path = run_dir / "sample_items.jsonl"
    (run_dir / f"ids-{len(ids)}.txt").write_text("\n".join(ids) + "\n")
    settings = {
        "started_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "sample_seed": SAMPLE_SEED,
        "per_task": PER_TASK,
        "n_ids": len(ids),
        "models": [m.name for m in models],
        "search": "inspect_ai web_search, internal providers openai/anthropic/gemini",
        "max_tokens": R.MAX_TOKENS,
        "epochs": 1,
        "batch": False,
        "production_key_labs": ["anthropic", "google", "openai"],
        "k1_removed_sentence": K1_NO_SEARCH.strip(),
    }
    with (run_dir / "settings.jsonl").open("a") as f:
        f.write(json.dumps(settings) + "\n")

    R.isolate({"openai", "anthropic", "google"}, frozenset({"openai", "anthropic", "google"}))
    from inspect_ai import eval as inspect_eval

    logs = inspect_eval(
        build_task(items_path, ids),
        model=[R.inspect_model(m) for m in models],
        epochs=1,
        log_dir=str(run_dir / "logs"),
        log_format="json",
        max_tokens=R.MAX_TOKENS,
        fail_on_error=False,
        retry_on_error=1,
        log_model_api=True,
        display="plain",
        max_tasks=3,
        max_connections=8,
    )
    by_name = {log.eval.model: log for log in logs}
    for m in models:
        log = by_name.get(m.name)
        if log is None:
            print(f"{m.name}: no log")
            continue
        tally = R.extract_responses(log, m, run_dir / "responses.jsonl")
        tin, tout, treason = R.usage_totals(log)
        print(f"{m.name}: {dict(tally)} in={tin} out={tout} reasoning={treason}", flush=True)
    print(run_dir)


if __name__ == "__main__":
    main()
