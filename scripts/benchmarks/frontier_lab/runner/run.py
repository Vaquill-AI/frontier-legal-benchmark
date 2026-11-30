"""Runs the frontier-lab legal benchmark on the three labs' APIs, inside the spend caps.

Runs in its own venv (see requirements.txt), never the app's .venv:

    V=.venv-frontier-lab/bin/python
    $V scripts/benchmarks/frontier_lab/runner/run.py plan --stage pilot      # costs, no calls
    $V scripts/benchmarks/frontier_lab/runner/run.py models                  # served IDs, free
    $V scripts/benchmarks/frontier_lab/runner/run.py run --stage pilot --mock --apply  # no lab
    $V scripts/benchmarks/frontier_lab/runner/run.py run --stage pilot --apply

Spend control, in order:

1. Keys come ONLY from BENCH_OPENAI_API_KEY, BENCH_ANTHROPIC_API_KEY and BENCH_GOOGLE_API_KEY,
   the separate keys each lab caps on its own side. A key equal to any value in the repo's
   .env (production) is refused. inspect_ai loads the nearest .env above its working
   directory, and inside VS Code it overrides the environment with it, so every run works
   from a fresh temporary directory with no .env above it, checked before any call.
2. Models run in tiers (small, then mid, then flagship), the three labs of a tier at once,
   so a token blow-up shows on the cheap tier first.
3. Before each tier, each model's cost is estimated from the tokens measured on earlier runs
   of the same model (the pilot), else from the plan's assumption. A model whose estimate
   would take its lab past its cap, or the benchmark past TOTAL_CAP_USD, does not run.
4. After each tier, the cost actually billed (batch price times the usage each API
   reported) is appended to build/runs/ledger.jsonl, which every later estimate reads.

The one exception to rule 1: `--use-production-key LAB [LAB]` runs a lab on its repo .env key,
which the owner authorized on 2026-11-17 for OpenAI ("start using the openai api key you
have"), Anthropic ("for claude, use the key inside .env") and Google (GEMINI_API_KEY, added
to .env by the owner for this). It is recorded in settings.json, and a production key has no
lab-side cap, so the runner's own cap check is the only spend control on that lab.

Nothing a lab returns is lost. inspect keeps batch ids in memory only, so a process that died
after submitting would leave batches the lab completes and bills with nothing on our side.
`record_batches` therefore writes every batch to `batches.jsonl` before and after it is
created (request bodies, then the batch id), and `fetch-raw RUN_DIR` saves the lab's own
batch object and result files under `<lab>_raw/`, after every tier and again on demand after
a crash. Recovery means rebuilding from those files, never paying for the same answers twice.

Each run directory holds the inspect logs (JSON, with the raw model API calls; long strings
such as reasoning sit in each sample's `attachments`), `responses.jsonl` (one row per item,
pass and model, the input to `score.py`), the item ids, the settings, `pip freeze`, and the
batch record and raw files above. build/ is gitignored and kept on this laptop only (owner,
2026-11-17: no off-laptop backup).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, find_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from task import BENCH, ITEMS, ROUND1, frontier_lab_legal, load_items

REPO = HERE.parents[3]
RUNS = ITEMS.parent / "runs"
LEDGER = RUNS / "ledger.jsonl"
# Round 1's ledger: the tokens it measured per model estimate a later round's cost before that
# round has measured its own. Its spend never counts against a later round's caps.
ROUND1_LEDGER = BENCH / "build" / "runs" / "ledger.jsonl"
SEED = int(os.environ.get("FRONTIER_SEED") or 20261114)  # the item set's seed (make_items.SEED)
PILOT_SIZE = 40
# The smoke stage: one real, non-batch call per model on items of these tasks, to prove the
# request shape and the answer parsing before a batch goes out. Billed at full price.
SMOKE_TASKS = ("A1_locate", "A5_verify") if ROUND1 else ("A1_locate", "A5_verify", "K2_identify")
# The one setting that is not a default: a ceiling on visible plus reasoning tokens, set
# identically for every model, about eight times the reasoning the plan assumes. It bounds
# the worst case of a batch; an answer cut off by it is logged, never silently dropped.
MAX_TOKENS = 16_000
BATCH_DISCOUNT = 0.5
ASSUMED_INPUT, ASSUMED_OUTPUT = 450, 2_150  # PLAN.md section 5, until a run measures them
# Round 1: $200 (owner, 2026-11-14). Round 2: $300 (owner, 2026-11-30, "Yes, I approved $300
# spend"), split in proportion to round 1's measured cost per sample with headroom for Google's
# 2026-12-01 price rise.
TOTAL_CAP_USD = 200.0 if ROUND1 else 300.0
CAPS_USD = (
    {"openai": 90.0, "anthropic": 75.0, "google": 35.0}
    if ROUND1
    # Re-split 2026-11-30 within the same $300 after the pilot measured Claude at 2,127 output
    # tokens per sample on this item mix (PLAN.round2.addendum.md section 3).
    else {"openai": 50.0, "anthropic": 200.0, "google": 50.0}
)
TIERS = ("small", "mid", "flagship")
EPOCHS_MAIN = 3


@dataclass(frozen=True)
class Model:
    name: str  # inspect's provider/model
    lab: str
    tier: str
    price_in: float  # USD per million tokens, standard tier, short context
    price_out: float  # output includes reasoning tokens on all three labs
    raised_from: str | None = None
    raised_in: float = 0.0
    raised_out: float = 0.0

    def prices(self, day: dt.date) -> tuple[float, float]:
        if self.raised_from and day >= dt.date.fromisoformat(self.raised_from):
            return self.raised_in, self.raised_out
        return self.price_in, self.price_out


# List prices read 2026-11-14 (research file 05); re-read them on the run date.
# 2026-11-17: OpenAI's models page now lists gpt-6.2-astra ($8/$40) as the flagship and
# gpt-6.2-sol ($2/$10) as the mid model; gpt-6-astra and gpt-6.1-sol are still served but
# no longer listed there. Anthropic and Google unchanged (Fable 5.2 newest, 2026-11-09;
# Gemini 4 Carbon strongest on the models page).
MODELS = (
    Model("openai/gpt-6-luna", "openai", "small", 0.10, 0.50),
    Model("anthropic/claude-haiku-5-5", "anthropic", "small", 0.10, 0.50),
    Model("google/gemini-3.5-flash-lite", "google", "small", 0.30, 2.50),
    Model("openai/gpt-6.2-sol", "openai", "mid", 2.0, 10.0),
    Model("anthropic/claude-sonnet-5-5", "anthropic", "mid", 2.0, 10.0),
    Model("google/gemini-4-argon", "google", "mid", 2.0, 10.0, "2026-12-01", 4.0, 20.0),
    Model("openai/gpt-6.2-astra", "openai", "flagship", 8.0, 40.0),
    Model("anthropic/claude-fable-5-2", "anthropic", "flagship", 8.0, 40.0),
    Model("google/gemini-4-carbon", "google", "flagship", 2.0, 10.0, "2026-12-01", 4.0, 20.0),
)

BENCH_KEYS = {
    "openai": ("BENCH_OPENAI_API_KEY", "OPENAI_API_KEY"),
    "anthropic": ("BENCH_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
    "google": ("BENCH_GOOGLE_API_KEY", "GOOGLE_API_KEY"),
}
# Labs the owner allowed to run on the repo .env key (2026-11-17), and the variable read there.
PRODUCTION_KEY_ALLOWED = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "google": "GEMINI_API_KEY",
}
# Everything else a provider SDK reads for credentials or for another endpoint.
_CLEARED = (
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_ORG_ID",
    "OPENAI_PROJECT_ID",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_PROFILE",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "VERTEX_API_KEY",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "GOOGLE_CLOUD_PROJECT",
)
# Per-lab request additions, so the reasoning a lab returns is kept. Claude's thinking text is
# omitted by default (`display: "omitted"`); "summarized" returns a readable summary. Anthropic:
# "display controls visibility only; thinking happens and is billed the same under every
# setting", so the default effort, the answers and the cost stand. Gemini already returns its
# thought summaries (inspect sends includeThoughts) and OpenAI returns only encrypted
# reasoning, so neither needs one. Added 2026-11-17, after the pilot was submitted.
MODEL_EXTRA_BODY: dict[str, dict] = {
    "anthropic": {"thinking": {"type": "adaptive", "display": "summarized"}},
}


# --- items -----------------------------------------------------------------------------------


def pilot_ids(rows: list[dict]) -> list[str]:
    """PILOT_SIZE items, each task in proportion to its share (largest remainder), seeded.

    The pilot measures tokens and checks the answer format. No item is ever chosen or
    dropped because of what a model answered."""
    by_task: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by_task[r["task"]].append(r["id"])
    exact = {t: PILOT_SIZE * len(v) / len(rows) for t, v in by_task.items()}
    quota = {t: math.floor(x) for t, x in exact.items()}
    short = PILOT_SIZE - sum(quota.values())
    for t in sorted(exact, key=lambda t: (quota[t] - exact[t], t))[:short]:
        quota[t] += 1
    rng = random.Random(f"{SEED}:pilot")
    return [i for t in sorted(by_task) for i in sorted(rng.sample(sorted(by_task[t]), quota[t]))]


def smoke_ids(rows: list[dict]) -> list[str]:
    """The first pilot item of each SMOKE_TASKS task."""
    task_of = {r["id"]: r["task"] for r in rows}
    out = []
    for t in SMOKE_TASKS:
        out += [i for i in pilot_ids(rows) if task_of[i] == t][:1]
    return out


def stage_ids(rows: list[dict], stage: str) -> list[str]:
    if stage == "smoke":
        return smoke_ids(rows)
    if stage == "pilot":
        return pilot_ids(rows)
    return [r["id"] for r in rows]


# --- money -----------------------------------------------------------------------------------


def read_ledger(path: Path = LEDGER) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def spent_by_lab(path: Path = LEDGER) -> Counter:
    out: Counter = Counter()
    for row in read_ledger(path):
        out[row["lab"]] += row["cost_usd"]
    return out


def tokens_per_sample(model: Model, path: Path = LEDGER) -> tuple[float, float, str]:
    rows = [r for r in read_ledger(path) if r["model"] == model.name and r["samples"]]
    basis = "measured"
    if not rows and path != ROUND1_LEDGER:
        rows = [r for r in read_ledger(ROUND1_LEDGER) if r["model"] == model.name and r["samples"]]
        basis = "measured_round1"
    if not rows:
        return ASSUMED_INPUT, ASSUMED_OUTPUT, "assumed"
    n = sum(r["samples"] for r in rows)
    return (
        sum(r["input_tokens"] for r in rows) / n,
        sum(r["output_tokens"] for r in rows) / n,
        basis,
    )


def batch_cost(
    model: Model,
    input_tokens: float,
    output_tokens: float,
    day: dt.date,
    discount: float = BATCH_DISCOUNT,
) -> float:
    """List price times tokens; `discount` is the batch factor (1.0 for a non-batch call)."""
    p_in, p_out = model.prices(day)
    return (input_tokens * p_in + output_tokens * p_out) / 1e6 * discount


def plan(
    models: list[Model],
    samples: int,
    day: dt.date,
    path: Path = LEDGER,
    discount: float = BATCH_DISCOUNT,
) -> list[dict]:
    """Each model's estimated and worst-case cost, and whether it fits under the caps given
    what is already spent and what the models before it in this plan would spend."""
    lab_total = spent_by_lab(path)
    total = sum(lab_total.values())
    out = []
    for m in models:
        tin, tout, basis = tokens_per_sample(m, path)
        est = batch_cost(m, samples * tin, samples * tout, day, discount)
        worst = batch_cost(m, samples * tin, samples * MAX_TOKENS, day, discount)
        fits = lab_total[m.lab] + est <= CAPS_USD[m.lab] and total + est <= TOTAL_CAP_USD
        if fits:
            lab_total[m.lab] += est
            total += est
        out.append(
            {
                "model": m,
                "samples": samples,
                "basis": basis,
                "est": est,
                "worst": worst,
                "fits": fits,
            }
        )
    return out


def print_plan(rows: list[dict], path: Path = LEDGER) -> None:
    for r in rows:
        m = r["model"]
        verdict = "fits" if r["fits"] else "OVER A CAP: will not run"
        print(
            f"  {m.name:<30} {r['samples']:>5} samples  est ${r['est']:7.2f} ({r['basis']}),"
            f" worst ${r['worst']:7.2f}  {verdict}"
        )
    spent = spent_by_lab(path)
    for lab, cap in CAPS_USD.items():
        planned = sum(r["est"] for r in rows if r["fits"] and r["model"].lab == lab)
        print(f"  {lab:<10} spent ${spent[lab]:6.2f} + planned ${planned:6.2f} of cap ${cap:.0f}")
    print(f"  total      spent ${sum(spent.values()):6.2f} of ${TOTAL_CAP_USD:.0f}")


# --- isolation -------------------------------------------------------------------------------


def isolate(labs: set[str], production_labs: frozenset[str] = frozenset()) -> Path:
    """Put only the benchmark's own keys in the environment, refuse a production key, and
    move to a working directory with no .env above it. Returns that directory.

    A lab in `production_labs` (only those in PRODUCTION_KEY_ALLOWED) takes its key from the
    repo .env instead, by the owner's explicit authorization."""
    refused = production_labs - set(PRODUCTION_KEY_ALLOWED)
    if refused:
        raise SystemExit(f"no authorization to use a production key for {sorted(refused)}")
    env_file = REPO / ".env"
    repo_env = dotenv_values(env_file) if env_file.exists() else {}
    production = {v for v in repo_env.values() if v}
    keys = {}
    for lab in sorted(labs):
        bench, _ = BENCH_KEYS[lab]
        if lab in production_labs:
            var = PRODUCTION_KEY_ALLOWED[lab]
            key = (repo_env.get(var) or "").strip()
            if not key:
                raise SystemExit(f"{var} is not set in {env_file}")
            keys[lab] = key
            continue
        key = os.environ.get(bench, "").strip()
        if not key:
            raise SystemExit(f"{bench} is not set: the benchmark runs only on its own capped key")
        if key in production:
            raise SystemExit(f"{bench} equals a value in {env_file}, a production key; refused")
        keys[lab] = key
    for var in _CLEARED:
        os.environ.pop(var, None)
    for lab, key in keys.items():
        os.environ[BENCH_KEYS[lab][1]] = key
    return fresh_workdir()


def fresh_workdir() -> Path:
    work = Path(tempfile.mkdtemp(prefix="frontier-bench-"))
    os.chdir(work)
    found = find_dotenv(usecwd=True)
    if found:
        raise SystemExit(f"{found} sits above {work}; inspect_ai would load its keys")
    return work


# --- nothing a lab returns is lost -----------------------------------------------------------

BATCHES_FILE = "batches.jsonl"
_LAB_OF_BATCHER = {
    "OpenAIBatcher": "openai",
    "AnthropicBatcher": "anthropic",
    "GoogleBatcher": "google",
}


def _append_synced(path: Path, row: dict, lock: threading.Lock) -> None:
    with lock, path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        f.flush()
        os.fsync(f.fileno())


def record_batches(run_dir: Path) -> None:
    """Write every batch inspect creates to BATCHES_FILE, before and after it is created.

    Before: the custom id and exact body of every request in it. After: the batch id. With
    both, the answers of a batch whose process died can be fetched (`fetch-raw`) and matched to
    their items, instead of paid for again. Wraps inspect's one batch-creation path, which
    every provider's batcher inherits (inspect_ai is pinned in requirements.txt)."""
    from inspect_ai.model._providers.util.batch import Batcher

    original = Batcher._wrapped_create_batch
    if getattr(original, "frontier_recorded", False):
        raise SystemExit("record_batches was already installed in this process")
    path = run_dir / BATCHES_FILE
    lock = threading.Lock()

    async def recorded(self, batch):  # type: ignore[no-untyped-def]
        lab = _LAB_OF_BATCHER.get(type(self).__name__, type(self).__name__)
        ids = [r.custom_id for r in batch]
        now = lambda: dt.datetime.now(dt.UTC).isoformat(timespec="seconds")  # noqa: E731
        _append_synced(
            path,
            {
                "event": "submitting",
                "ts": now(),
                "lab": lab,
                "n": len(batch),
                "requests": [{"custom_id": r.custom_id, "request": r.request} for r in batch],
            },
            lock,
        )
        try:
            batch_id = await original(self, batch)
        except BaseException as exc:
            _append_synced(
                path,
                {
                    "event": "create_failed",
                    "ts": now(),
                    "lab": lab,
                    "custom_ids": ids,
                    "error": repr(exc),
                },
                lock,
            )
            raise
        _append_synced(
            path,
            {"event": "created", "ts": now(), "lab": lab, "batch_id": batch_id, "custom_ids": ids},
            lock,
        )
        return batch_id

    recorded.frontier_recorded = True  # type: ignore[attr-defined]
    Batcher._wrapped_create_batch = recorded  # type: ignore[method-assign]


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def fetch_raw_files(run_dir: Path) -> dict[str, str]:
    """Save each recorded batch's own files from the lab, as the lab returned them.

    OpenAI: the batch object, and its input, output and error files, under openai_raw/<id>/.
    Anthropic: the batch object, and its results stream, under anthropic_raw/<id>/.
    Google: the batch job, and its result file, under google_raw/<id with / as _>/ (Gemini
    does not serve back an uploaded input file; the request bodies are in BATCHES_FILE). A file
    already saved is not fetched again; a batch still running is reported and fetched on a
    later call. Fetching files and results costs nothing. Returns {batch_id: status}.

    Retention (lab docs, read 2026-11-17), so a dead run must be fetched in time: Google deletes
    files 48 hours after creation and expires a job pending or running past 48 hours with no
    results; Anthropic keeps results 29 days; OpenAI keeps output and error files 30 days."""
    path = run_dir / BATCHES_FILE
    if not path.exists():
        return {}
    created = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row.get("event") == "created":
            created[row["batch_id"]] = row["lab"]
    status: dict[str, str] = {}
    oa = an = gg = None
    for batch_id, lab in created.items():
        if lab == "openai":
            if oa is None:
                from openai import OpenAI

                oa = OpenAI()
            b = oa.batches.retrieve(batch_id)
            out = run_dir / "openai_raw" / batch_id
            out.mkdir(parents=True, exist_ok=True)
            _write_atomic(out / "batch.json", b.model_dump_json(indent=2).encode())
            for file_id, name in (
                (b.input_file_id, "input"),
                (b.output_file_id, "output"),
                (b.error_file_id, "error"),
            ):
                target = out / f"{name}.jsonl"
                if file_id and not target.exists():
                    _write_atomic(target, oa.files.content(file_id).read())
            status[batch_id] = b.status
        elif lab == "anthropic":
            if an is None:
                from anthropic import Anthropic

                an = Anthropic()
            b = an.messages.batches.retrieve(batch_id)
            out = run_dir / "anthropic_raw" / batch_id
            out.mkdir(parents=True, exist_ok=True)
            _write_atomic(out / "batch.json", b.model_dump_json(indent=2).encode())
            target = out / "results.jsonl"
            if b.processing_status == "ended" and not target.exists():
                lines = [
                    json.dumps(e.model_dump(mode="json"), ensure_ascii=False)
                    for e in an.messages.batches.results(batch_id)
                ]
                _write_atomic(target, ("\n".join(lines) + "\n").encode())
            status[batch_id] = b.processing_status
        elif lab == "google":
            if gg is None:
                from google import genai

                gg = genai.Client()
            b = gg.batches.get(name=batch_id)
            out = run_dir / "google_raw" / batch_id.replace("/", "_")
            out.mkdir(parents=True, exist_ok=True)
            _write_atomic(out / "batch.json", b.model_dump_json(indent=2).encode())
            target = out / "results.jsonl"
            if b.dest and b.dest.file_name and not target.exists():
                _write_atomic(target, gg.files.download(file=b.dest.file_name))
            status[batch_id] = b.state.name if b.state else "UNKNOWN"
        else:
            status[batch_id] = f"unknown lab {lab}"
    return status


def unrecorded_batches(run_dir: Path, labs: set[str]) -> list[str]:
    """Batches the lab lists as created since this run started that BATCHES_FILE lacks: the
    sign of a process that died between creating a batch and recording it."""
    settings = json.loads((run_dir / "settings.json").read_text())
    since = float(settings["started_at"])
    known = set()
    if (run_dir / BATCHES_FILE).exists():
        for line in (run_dir / BATCHES_FILE).read_text().splitlines():
            row = json.loads(line)
            if row.get("event") == "created":
                known.add(row["batch_id"])
    found = []
    if "openai" in labs:
        from openai import OpenAI

        found += [
            f"openai {b.id} {b.status}"
            for b in OpenAI().batches.list(limit=100).data
            if b.created_at >= since and b.id not in known
        ]
    if "anthropic" in labs:
        from anthropic import Anthropic

        found += [
            f"anthropic {b.id} {b.processing_status}"
            for b in Anthropic().messages.batches.list(limit=100).data
            if b.created_at.timestamp() >= since and b.id not in known
        ]
    if "google" in labs:
        from google import genai

        client = genai.Client()  # held: a collected client closes the lazy pager's session
        found += [
            f"google {b.name} {b.state.name if b.state else 'UNKNOWN'}"
            for b in client.batches.list(config={"page_size": 100})
            if b.create_time and b.create_time.timestamp() >= since and b.name not in known
        ]
    return found


def fetch_raw(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    settings = json.loads((run_dir / "settings.json").read_text())
    labs = {lab for lab in BENCH_KEYS if any(m.startswith(f"{lab}/") for m in settings["models"])}
    isolate(labs, frozenset(settings.get("production_key_labs") or ()))
    for batch_id, st in fetch_raw_files(run_dir).items():
        print(f"  {batch_id}: {st}")
    for line in unrecorded_batches(run_dir, labs):
        print(f"  NOT IN {BATCHES_FILE}: {line}")


# --- running ---------------------------------------------------------------------------------


def extract_responses(log, model: Model, out: Path) -> Counter:
    """One row per item and pass: what `score.py` reads. Returns a tally of stop reasons."""
    tally: Counter = Counter()
    with out.open("a") as f:
        for s in log.samples or []:
            o = s.output
            choice = o.choices[0] if o and o.choices else None
            stop = choice.stop_reason if choice else None
            tally["error" if s.error else (stop or "none")] += 1
            row = {
                "id": s.id,
                "epoch": s.epoch,
                "model": model.name,
                "lab": model.lab,
                "tier": model.tier,
                "served_model": o.model if o else None,
                "completion": o.completion if o else None,
                "stop_reason": stop,
                "usage": o.usage.model_dump() if o and o.usage else None,
                "error": s.error.message if s.error else None,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return tally


def usage_totals(log) -> tuple[int, int, int]:
    """(input, output, reasoning) tokens the API reported. Cache reads and writes are counted
    as full-price input, an upper bound: these prompts are too short to cache."""
    tin = tout = treason = 0
    for u in (log.stats.model_usage or {}).values():
        tin += u.input_tokens + (u.input_tokens_cache_write or 0) + (u.input_tokens_cache_read or 0)
        tout += u.output_tokens
        treason += u.reasoning_tokens or 0
    return tin, tout, treason


def run_stage(args: argparse.Namespace) -> None:
    from inspect_ai import eval as inspect_eval

    rows = load_items()
    ids = stage_ids(rows, args.stage)
    epochs = 1 if args.stage in ("smoke", "pilot") else args.epochs
    models = select_models(args.models)
    production_labs = frozenset(args.use_production_key or ())
    use_batch = not args.mock and args.stage != "smoke"
    discount = BATCH_DISCOUNT if use_batch else 1.0
    day = dt.date.today()
    ledger = LEDGER
    print(f"{args.stage}: {len(ids)} items x {epochs} pass(es) x {len(models)} models")
    print_plan(plan(models, len(ids) * epochs, day, ledger, discount), ledger)
    if not args.apply:
        print("plan only; pass --apply to run")
        return

    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    started_at = time.time()
    if args.mock:
        run_dir = Path(tempfile.mkdtemp(prefix="frontier-bench-mock-run-"))
        ledger = run_dir / "ledger.jsonl"
        fresh_workdir()
    else:
        run_dir = RUNS / f"{args.stage}-{stamp}"
        isolate({m.lab for m in models}, production_labs)
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"run directory: {run_dir}", flush=True)
    if use_batch:
        record_batches(run_dir)
    ids_file = run_dir / "ids.txt"
    ids_file.write_text("\n".join(ids) + "\n")
    freeze = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True
    )
    (run_dir / "pip-freeze.txt").write_text(freeze.stdout)
    settings = {
        "stage": args.stage,
        "date": day.isoformat(),
        "epochs": epochs,
        "items": len(ids),
        "max_tokens": MAX_TOKENS,
        "batch": use_batch,
        "models": [m.name for m in models],
        "caps_usd": CAPS_USD,
        "mock": args.mock,
        "started_at": started_at,
        # Labs run on the repo .env key by the owner's authorization of 2026-11-17.
        "production_key_labs": sorted(production_labs),
        "model_extra_body": {
            m.name: MODEL_EXTRA_BODY[m.lab] for m in models if m.lab in MODEL_EXTRA_BODY
        },
    }
    (run_dir / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    responses = run_dir / "responses.jsonl"

    for tier in TIERS:
        tier_models = [m for m in models if m.tier == tier]
        go = []
        for r in plan(tier_models, len(ids) * epochs, day, ledger, discount):
            if r["fits"]:
                go.append(r["model"])
            else:
                print(f"SKIP {r['model'].name}: est ${r['est']:.2f} would pass a cap")
        if not go:
            continue
        print(f"tier {tier}: {', '.join(m.name for m in go)}", flush=True)
        common = {
            "epochs": epochs,
            "log_dir": str(run_dir / "logs"),
            "log_format": "json",
            "max_tokens": MAX_TOKENS,
            "fail_on_error": False,
            "retry_on_error": 1,
            "log_model_api": True,
            "display": "plain",
        }
        task = frontier_lab_legal(ids=str(ids_file))
        if args.mock:  # one call per model: every model is the same mock
            pairs = [(m, inspect_eval(task, model="mockllm/model", **common)[0]) for m in go]
        else:
            logs = inspect_eval(
                task, model=[inspect_model(m) for m in go], batch=use_batch, max_tasks=3, **common
            )
            by_name = {log.eval.model: log for log in logs}
            pairs = [(m, by_name[m.name]) for m in go if m.name in by_name]
        for m, log in pairs:
            tin, tout, treason = usage_totals(log)
            n = len(log.samples or [])
            cost = 0.0 if args.mock else batch_cost(m, tin, tout, day, discount)
            tally = extract_responses(log, m, responses)
            entry = {
                "ts": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                "run": run_dir.name,
                "stage": args.stage,
                "model": m.name,
                "lab": m.lab,
                "tier": m.tier,
                "samples": n,
                "epochs": epochs,
                "input_tokens": tin,
                "output_tokens": tout,
                "reasoning_tokens": treason,
                "cost_usd": round(cost, 4),
                "status": log.status,
                "stop_reasons": dict(tally),
                "log": Path(log.location).name if log.location else None,
            }
            with ledger.open("a") as f:
                f.write(json.dumps(entry) + "\n")
            print(
                f"  {m.name}: {n} samples, {tin} in / {tout} out ({treason} reasoning),"
                f" ${cost:.2f}, {log.status}, {dict(tally)}",
                flush=True,
            )
        if use_batch:
            # After the money and the answers are written: a failed download is retried by
            # `fetch-raw RUN_DIR`, never by running the batch again.
            try:
                for batch_id, st in fetch_raw_files(run_dir).items():
                    print(f"  raw files {batch_id}: {st}", flush=True)
            except Exception as exc:
                print(f"  raw file fetch failed ({exc!r}); run fetch-raw {run_dir}", flush=True)
    print(f"run directory: {run_dir}")
    print_plan([], ledger)


def inspect_model(m: Model):  # type: ignore[no-untyped-def]
    """The model as inspect takes it: a name, or a Model carrying its lab's MODEL_EXTRA_BODY."""
    extra = MODEL_EXTRA_BODY.get(m.lab)
    if not extra:
        return m.name
    from inspect_ai.model import get_model

    # A model arg, not GenerateConfig.extra_body: inspect's Anthropic provider lifts only
    # metadata and service_tier from the config's extra_body (measured 2026-11-17: `thinking`
    # there never reached the API), while the model arg is merged into the request body, and
    # into each Batches API request too (`_anthropic_batch.py`).
    return get_model(m.name, extra_body=extra)


def select_models(names: list[str] | None) -> list[Model]:
    if not names:
        return list(MODELS)
    picked = [m for m in MODELS if any(n in (m.name, m.tier, m.lab) for n in names)]
    if not picked:
        raise SystemExit(f"no model matches {names}")
    return picked


def list_models(args: argparse.Namespace) -> None:
    """Each lab's served model IDs against the roster (listing models is free)."""
    labs = {m.lab for m in select_models(args.models)}
    isolate(labs, frozenset(args.use_production_key or ()))
    served: dict[str, set[str]] = {}
    if "openai" in labs:
        from openai import OpenAI

        served["openai"] = {m.id for m in OpenAI().models.list()}
    if "anthropic" in labs:
        from anthropic import Anthropic

        served["anthropic"] = {m.id for m in Anthropic().models.list()}
    if "google" in labs:
        from google import genai

        # Held in a name: the pager fetches lazily, and a collected client closes its session.
        client = genai.Client()
        served["google"] = {(m.name or "").removeprefix("models/") for m in client.models.list()}
    for m in MODELS:
        if m.lab in served:
            listed = m.name.split("/", 1)[1] in served[m.lab]
            print(f"  {m.name:<30} {'listed' if listed else 'NOT LISTED'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    production_key = {
        "nargs": "+",
        "choices": sorted(BENCH_KEYS),
        "help": "labs to run on the repo .env key (owner-authorized: openai, anthropic, google)",
    }
    for name in ("plan", "run"):
        p = sub.add_parser(name)
        p.add_argument("--stage", choices=("smoke", "pilot", "main"), required=True)
        p.add_argument("--epochs", type=int, default=EPOCHS_MAIN)
        p.add_argument("--models", nargs="*", help="model names, tiers or labs")
        if name == "run":
            p.add_argument("--apply", action="store_true")
            p.add_argument("--mock", action="store_true", help="inspect's mock model, no lab")
            p.add_argument("--use-production-key", **production_key)
    m = sub.add_parser("models")
    m.add_argument("--models", nargs="*")
    m.add_argument("--use-production-key", **production_key)
    f = sub.add_parser("fetch-raw", help="save a run's batch files from the labs (free)")
    f.add_argument("run_dir")
    args = ap.parse_args()
    if args.cmd == "models":
        list_models(args)
    elif args.cmd == "fetch-raw":
        fetch_raw(args)
    else:
        if args.cmd == "plan":
            args.apply = args.mock = False
            args.use_production_key = None
        run_stage(args)


if __name__ == "__main__":
    main()
