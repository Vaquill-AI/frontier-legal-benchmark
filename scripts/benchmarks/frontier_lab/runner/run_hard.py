"""Run the hard-to-look-up test (round 3) on the three flagship models.

A thin layer over `run.py` (the runner of the first test, unchanged): it points the runner at
the locked round-3 items and sets round 3's own seed, smoke kinds and spending caps. Every
other behavior (batch, isolation, ledger, raw-file capture, max_tokens 16,000, default
settings) is `run.py`'s.

Closed book, 3 passes, batch:
    .venv-frontier-lab/bin/python scripts/benchmarks/frontier_lab/runner/run_hard.py plan --stage main --models flagship
    .venv-frontier-lab/bin/python scripts/benchmarks/frontier_lab/runner/run_hard.py run --stage smoke --models flagship --apply --use-production-key openai anthropic google
    (then --stage pilot, then --stage main)

With each company's own web search, one pass, live API, the locked 300-question sample
(`search_ids.txt`), staged in slices:
    .venv-frontier-lab/bin/python scripts/benchmarks/frontier_lab/runner/run_hard.py search --first 21
    .venv-frontier-lab/bin/python scripts/benchmarks/frontier_lab/runner/run_hard.py search --slice 21:300 --run <dir>

Score with the app venv:
    .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.score_hard <run_dir> ...
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R3 = HERE.parents[3] / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3/locked"
os.environ["FRONTIER_BUILD"] = str(R3)  # read by task.py at import
sys.path.insert(0, str(HERE))

import run as R
from task import ITEMS, load_items

if ITEMS.resolve() != (R3 / "run_items.jsonl").resolve():
    raise SystemExit(f"runner resolved {ITEMS}, not the round-3 items")

R.SEED = 20261201
R.SMOKE_TASKS = ("H3_publaw", "H6_register", "H7_overruled")
# Round 3 caps (closed book and search together), set before any round-3 request. The owner
# funded Anthropic $250, OpenAI $75, Google $60 on 2026-11-30; the caps stay under those.
R.CAPS_USD = {"openai": 60.0, "anthropic": 220.0, "google": 50.0}
R.TOTAL_CAP_USD = 300.0
SEARCH_IDS = R3 / "search_ids.txt"
FLAGSHIPS = [m for m in R.MODELS if m.tier == "flagship"]


def search(argv: list[str]) -> None:
    from inspect_ai import Task
    from inspect_ai import eval as inspect_eval
    from inspect_ai.dataset import MemoryDataset, Sample
    from inspect_ai.solver import generate, use_tools
    from inspect_ai.tool import web_search

    ap = argparse.ArgumentParser(prog="run_hard.py search")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--first", type=int, help="new run: the first N search-sample ids")
    g.add_argument("--slice", help="existing run: ids START:END of the search sample")
    ap.add_argument("--run", help="existing run directory (for --slice)")
    ap.add_argument("--models", nargs="*", help="labs or model names (default: all three)")
    args = ap.parse_args(argv)
    models = [
        m for m in FLAGSHIPS if not args.models or m.lab in args.models or m.name in args.models
    ]
    order = SEARCH_IDS.read_text().split()
    if args.first:
        run_dir = R.RUNS / f"search-{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}"
        run_dir.mkdir(parents=True)
        ids = order[: args.first]
    else:
        run_dir = Path(args.run).resolve()
        a, b = (int(x) for x in args.slice.split(":"))
        ids = order[a:b]
    (run_dir / f"ids-{len(ids)}.txt").write_text("\n".join(ids) + "\n")
    with (run_dir / "settings.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "started_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                    "n_ids": len(ids),
                    "models": [m.name for m in models],
                    "search": "inspect_ai web_search, internal providers openai/anthropic/gemini",
                    "max_tokens": R.MAX_TOKENS,
                    "epochs": 1,
                    "batch": False,
                    "production_key_labs": ["anthropic", "google", "openai"],
                }
            )
            + "\n"
        )
    rows = load_items(ITEMS, ids)
    task = Task(
        dataset=MemoryDataset(
            [Sample(id=r["id"], input=r["prompt"], metadata={"task": r["task"]}) for r in rows],
            name="frontier_lab_hard_search",
        ),
        solver=[use_tools(web_search(["openai", "anthropic", "gemini"])), generate()],
    )
    R.isolate({"openai", "anthropic", "google"}, frozenset({"openai", "anthropic", "google"}))
    logs = inspect_eval(
        task,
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
        cost = R.batch_cost(m, tin, tout, dt.date.today(), 1.0)
        with R.LEDGER.open("a") as f:
            f.write(
                json.dumps(
                    {
                        "ts": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                        "run": run_dir.name,
                        "stage": "search",
                        "model": m.name,
                        "lab": m.lab,
                        "tier": m.tier,
                        "samples": len(log.samples or []),
                        "epochs": 1,
                        "input_tokens": tin,
                        "output_tokens": tout,
                        "reasoning_tokens": treason,
                        "cost_usd": round(cost, 4),
                        "cost_note": "tokens only; search fees billed separately",
                        "status": log.status,
                        "stop_reasons": dict(tally),
                    }
                )
                + "\n"
            )
        print(
            f"{m.name}: {dict(tally)} in={tin} out={tout} reasoning={treason} ~${cost:.2f} + search fees",
            flush=True,
        )
    print(run_dir)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        R.RUNS.mkdir(parents=True, exist_ok=True)
        search(sys.argv[2:])
    else:
        R.main()
