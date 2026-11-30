"""Scores a benchmark run offline: responses, then verdicts, then per-model rates with 95% CIs.

Runs from the repo root in either venv (it needs only httpx, numpy, rapidfuzz, python-dotenv):

    python -m scripts.benchmarks.frontier_lab.score_run RUN_DIR [RUN_DIR ...]            # plan
    python -m scripts.benchmarks.frontier_lab.score_run RUN_DIR [RUN_DIR ...] --apply    # score
    python -m scripts.benchmarks.frontier_lab.score_run RUN_DIR [RUN_DIR ...] --offline  # cache only

Only A1 (locate) needs the oracle. Each cited provision is resolved through the public batch
resolver. When the resolved section is not the gold one, its served text is fetched to check
whether the passage is there (a twin provision). Both go into `build/score_cache/`, the frozen
snapshot the verdicts rest on. `--offline` scores from that cache alone and stops on a miss,
which is how anyone re-scores the published logs without a key.

A row whose API call failed after the runner's retry is NO_RESPONSE. An item a model has no row
for is MISSING. Neither is a pass, and both are counted, so a gap is visible, never silent.

Statistics (PLAN.md section 6). An item's score is its PASS rate over its passes. No two items
share a source section, so the item is the cluster. Each task's rate is the mean over its
items. The composite is the mean of the six task rates, every task weighted equally. 95%
intervals come from a bootstrap that resamples items within each task (task sizes are fixed by
design), with one seed. Each pre-declared pair (two labs, same tier) is compared on the same
resampled items. Its two-sided bootstrap p-value is Holm-corrected over the nine pairs.
Pairs are tested only when every task holds MIN_TASK_ITEMS_FOR_PAIRS items: a task of one item
resamples to the same value every draw, so the difference has no variance and the p-value
falls to its floor (the 2026-11-17 smoke run read "separated, p 0.0002" on two items). A smoke
or pilot run therefore reports its pairs as not tested.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx
import numpy as np
from dotenv import dotenv_values

from scripts.benchmarks.frontier_lab.paths import BUILD as _BUILD
from scripts.benchmarks.frontier_lab.score import (
    ABSTAIN,
    FAIL,
    FORMAT_ERROR,
    PASS,
    UNRESOLVED,
    UNRESOLVED_NOT_HELD,
    Oracle,
    parse_answer,
    score,
)

REPO = Path(__file__).resolve().parents[3]
BUILD = _BUILD
# A later round runs (and so scores) `run_items.jsonl`: its statute and case-law items together.
ITEMS = BUILD / ("run_items.jsonl" if (BUILD / "run_items.jsonl").exists() else "items.jsonl")
VERDICTS = BUILD / "hand_check_verdicts.csv"
# Verdicts reached later sit in their own files, so the registered hash of VERDICTS still holds;
# the same pre-registered rule applies to all of them.
LATE_VERDICTS = (
    BUILD / "hand_check_verdicts_late_negatives.csv",  # drawn after the hand check, before the run
    BUILD / "hand_check_verdicts_post_run.csv",  # found by the post-run hand validation
)
CACHE = BUILD / "score_cache"
DEFAULT_BASE = "https://api.vaquill.ai"
PREFIX = "/api/v1/us/statutes"
USER_AGENT = "frontier-lab-legal-benchmark/1.0"
RESOLVE_BATCH = 50
CREDITS_RESOLVE, CREDITS_BODY = 2, 6
NO_RESPONSE, MISSING = "NO_RESPONSE", "MISSING"
OUTCOMES = (
    PASS,
    FAIL,
    ABSTAIN,
    UNRESOLVED,
    UNRESOLVED_NOT_HELD,
    FORMAT_ERROR,
    NO_RESPONSE,
    MISSING,
)
TASKS = ("A1_locate", "A2_quote", "A3_pinpoint", "A4_currency", "A5_verify", "C_status")
# Round 2's case-law tasks: reported in their own table with their own bootstrap, never inside the
# registered composite (which stays the six statute tasks). A separate Bootstrap keeps the statute
# draws, and so every statute figure, identical to a run without case law.
CASELAW_TASKS = ("K1_exists", "K2_identify", "K3_cite")
LABS = ("openai", "anthropic", "google")
SEED = 20261114
BOOTSTRAP = 10_000
ALPHA = 0.05
# Fewest items a task may hold for the pair test to run. The main run's smallest task (A5) has 20.
MIN_TASK_ITEMS_FOR_PAIRS = 10


# --- inputs ----------------------------------------------------------------------------------


def load_items(path: Path = ITEMS) -> dict[str, dict]:
    return {r["id"]: r for r in map(json.loads, path.read_text().splitlines()) if r}


HAND_VERDICTS = ("right", "wrong", "unverifiable", "")


def dropped_negatives(items: dict[str, dict], path: Path = VERDICTS) -> dict[str, str]:
    """Status negatives the hand check judged `wrong`, as {item id: citation}.

    Pre-registered rule (2026-11-18): a negative judged wrong after the run is dropped at
    scoring, never re-asked, because replacing it would put an item in the set that no model
    answered. A `wrong` row matching no item (one replaced before the run) drops nothing. Any
    verdict other than right, wrong or blank stops the scorer: a typo must not keep an item."""
    if not path.exists():
        return {}
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    bad = sorted({r.get("verdict", "") for r in rows} - set(HAND_VERDICTS))
    if bad:
        raise SystemExit(
            f"{path.name}: unknown verdict(s) {bad}; use right, wrong, unverifiable or blank"
        )
    wrong = {r["citation"].strip() for r in rows if r["verdict"].strip() == "wrong"}
    return {
        iid: it["meta"]["citation"]
        for iid, it in items.items()
        if it["task"] == "C_status"
        and it["gold"].get("status") != "in_force"
        and it["meta"].get("citation") in wrong
    }


CORRECTION_ACTIONS = ("drop", "replace_gold")


def gold_sha256(gold: dict) -> str:
    return hashlib.sha256(
        json.dumps(gold, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def gold_corrections(
    items: dict[str, dict], path: Path
) -> tuple[dict[str, dict], dict[str, str], dict[str, str]]:
    """Apply post-run gold corrections; returns (items, {dropped id: reason}, {replaced id: reason}).

    NOT part of the pre-registered analysis: it runs only on `--corrections`, so the registered
    scoring stays reproducible and both can be reported side by side. Each JSONL row is
    {"id", "action": "drop" | "replace_gold", "original_gold_sha256", "gold" (replace only),
    "reason"}. A correction pins the gold it was written against, and a replacement keeps the
    gold's keys: a row that matches no item, pins another gold, or changes what the gold holds
    stops the scorer instead of quietly scoring something else."""
    out = dict(items)
    dropped: dict[str, str] = {}
    replaced: dict[str, str] = {}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        iid, action = row.get("id"), row.get("action")
        if iid not in items:
            raise SystemExit(f"{path.name}:{n}: no item {iid!r}")
        if iid in dropped or iid in replaced:
            raise SystemExit(f"{path.name}:{n}: {iid} corrected twice")
        if action not in CORRECTION_ACTIONS:
            raise SystemExit(f"{path.name}:{n}: unknown action {action!r}")
        if row.get("original_gold_sha256") != gold_sha256(items[iid]["gold"]):
            raise SystemExit(f"{path.name}:{n}: {iid} pins a gold this items file does not hold")
        if not str(row.get("reason") or "").strip():
            raise SystemExit(f"{path.name}:{n}: {iid} has no reason")
        if action == "drop":
            dropped[iid] = row["reason"]
            continue
        gold = row.get("gold")
        if not isinstance(gold, dict) or set(gold) != set(items[iid]["gold"]):
            raise SystemExit(f"{path.name}:{n}: {iid} replacement must keep the gold's keys")
        out[iid] = {**items[iid], "gold": gold}
        replaced[iid] = row["reason"]
    return out, dropped, replaced


def load_responses(run_dirs: list[Path]) -> dict[tuple[str, str, int], dict]:
    """One row per (model, item, pass). An answer replaces a failed call for the same key, so
    a rerun of the failures can be passed next to the first run. Two answers for one key are
    refused: which one counts would otherwise depend on the order of the arguments."""
    rows: dict[tuple[str, str, int], dict] = {}
    for d in run_dirs:
        for line in (Path(d) / "responses.jsonl").read_text().splitlines():
            if not line:
                continue
            r = json.loads(line)
            key = (r["model"], r["id"], int(r["epoch"]))
            old = rows.get(key)
            if old is None or (old["error"] and not r["error"]):
                rows[key] = r
            elif not old["error"] and not r["error"]:
                raise SystemExit(f"two answers for {key}: pass each run directory once")
    return rows


def a1_citations(rows: dict, items: dict) -> set[str]:
    out = set()
    for (_, iid, _), r in rows.items():
        if items[iid]["task"] != "A1_locate" or r["error"]:
            continue
        cite = (parse_answer(r["completion"]) or {}).get("citation")
        if isinstance(cite, str) and cite:
            out.add(cite)
    return out


# --- oracle fetchers -------------------------------------------------------------------------


class DataApi:
    """The two oracle calls, one at a time with a pause between them: a few thousand
    citations at most, never a burst against production."""

    def __init__(self, base: str, pause: float):
        # The environment first, then the repo .env; absent from both is a hard stop.
        key = os.environ.get("VAQUILL_API_KEY")
        if not key:
            key = dotenv_values(REPO / ".env").get("VAQUILL_API_KEY")
        if not key:
            raise SystemExit("VAQUILL_API_KEY is not set")
        self.client = httpx.Client(
            base_url=base,
            headers={"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT},
            timeout=120,
        )
        self.pause = pause
        self.calls = Counter()

    def _send(self, method: str, path: str, **kw) -> httpx.Response:
        if sum(self.calls.values()):
            time.sleep(self.pause)
        self.calls[path.rsplit("/", 1)[-1] if method == "POST" else "body"] += 1
        return self.client.request(method, path, **kw)

    def resolve(self, cites: list[str]) -> list[dict]:
        resp = self._send("POST", f"{PREFIX}/resolve", json={"citations": cites})
        if resp.status_code == 422 and len(cites) > 1:  # one malformed answer: go one by one
            return [r for c in cites for r in self.resolve([c])]
        if resp.status_code == 422:
            return [{"resolved": False, "missReason": "rejected_by_resolver", "http": 422}]
        resp.raise_for_status()
        results = resp.json().get("results") or []
        got = [(r.get("inputCitation") or "").strip() for r in results]
        if got != [c.strip() for c in cites]:
            raise SystemExit(f"resolver answered {len(results)} for {len(cites)}, or out of order")
        return results

    def body(self, act_id: str) -> dict | None:
        """The served plain text only: all the containment check reads, and the least text
        republished with the cache."""
        resp = self._send("GET", f"{PREFIX}/section/{act_id}/body")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        b = resp.json()
        return {"actId": b.get("actId"), "plain": b.get("plain")}


def _offline(*_args):
    raise SystemExit("an answer is not in build/score_cache/ and --offline makes no calls")


# --- verdicts --------------------------------------------------------------------------------


def score_all(rows: dict, items: dict, oracle: Oracle) -> list[dict]:
    """Every (model, item, pass) in the run gets one verdict, MISSING included."""
    universe = sorted({iid for (_, iid, _) in rows})
    passes: dict[str, int] = defaultdict(int)
    meta: dict[str, dict] = {}
    for (model, _, ep), r in rows.items():
        passes[model] = max(passes[model], ep)
        meta[model] = {"lab": r.get("lab"), "tier": r.get("tier")}
    out = []
    for model in sorted(passes):
        for iid in universe:
            item = items[iid]
            for ep in range(1, passes[model] + 1):
                r = rows.get((model, iid, ep))
                if r is None:
                    v = {"outcome": MISSING}
                elif r["error"] or r["completion"] is None:
                    v = {"outcome": NO_RESPONSE, "api_error": r["error"]}
                else:
                    v = score(item, r["completion"], oracle)
                out.append(
                    {
                        "model": model,
                        **meta[model],
                        "id": iid,
                        "epoch": ep,
                        "task": item["task"],
                        "gold_status": item["gold"].get("status"),
                        "stop_reason": r.get("stop_reason") if r else None,
                        "served_model": r.get("served_model") if r else None,
                        **v,
                    }
                )
    return out


# --- statistics ------------------------------------------------------------------------------


def item_scores(verdicts: list[dict]) -> dict[str, dict[str, dict[str, float]]]:
    """model -> task -> item -> PASS rate over its passes."""
    hits: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for v in verdicts:
        hits[(v["model"], v["task"], v["id"])].append(v["outcome"] == PASS)
    out: dict = defaultdict(lambda: defaultdict(dict))
    for (model, task, iid), h in hits.items():
        out[model][task][iid] = sum(h) / len(h)
    return out


class Bootstrap:
    """Item resampling within each task, the same draws for every model, so a difference
    between two models is measured on the same items (a paired comparison)."""

    def __init__(
        self,
        ids_by_task: dict[str, list[str]],
        n: int = BOOTSTRAP,
        seed: int = SEED,
        tasks: tuple[str, ...] = TASKS,
    ):
        rng = np.random.default_rng(seed)
        self.tasks = [t for t in tasks if ids_by_task.get(t)]
        self.ids = {t: ids_by_task[t] for t in self.tasks}
        self.draw = {
            t: rng.integers(0, len(self.ids[t]), size=(n, len(self.ids[t]))) for t in self.tasks
        }

    def arrays(self, per_task: dict[str, dict[str, float]]) -> dict[str, np.ndarray]:
        return {t: np.array([per_task[t][i] for i in self.ids[t]]) for t in self.tasks}

    def task(self, arr: np.ndarray, task: str) -> np.ndarray:
        return arr[self.draw[task]].mean(axis=1)

    def composite(self, arrays: dict[str, np.ndarray]) -> np.ndarray:
        return np.mean([self.task(arrays[t], t) for t in self.tasks], axis=0)


def ci(samples: np.ndarray) -> list[float]:
    lo, hi = np.percentile(samples, [100 * ALPHA / 2, 100 * (1 - ALPHA / 2)])
    return [round(float(lo), 4), round(float(hi), 4)]


def two_sided_p(diffs: np.ndarray) -> float:
    n = len(diffs)
    tail = min(int((diffs <= 0).sum()), int((diffs >= 0).sum()))
    return min(1.0, 2 * (tail + 1) / (n + 1))


def holm(pvalues: list[float]) -> list[float]:
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adjusted = [0.0] * len(pvalues)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def declared_pairs(models: dict[str, dict]) -> list[tuple[str, str]]:
    """Same tier, two labs: three pairs per tier, nine in all. Fixed before any result."""
    pairs = []
    for tier in ("small", "mid", "flagship"):
        by_lab = {m["lab"]: name for name, m in models.items() if m["tier"] == tier}
        for i, a in enumerate(LABS):
            for b in LABS[i + 1 :]:
                if a in by_lab and b in by_lab:
                    pairs.append((by_lab[a], by_lab[b]))
    return pairs


def _lenient_a1(rows: list[dict]) -> float | None:
    a1 = [v for v in rows if v["task"] == "A1_locate"]
    if not a1:
        return None
    ok = sum(1 for v in a1 if v["outcome"] == PASS or v.get("would_pass_if_lenient"))
    return round(ok / len(a1), 4)


def summarize(verdicts: list[dict]) -> dict:
    scores = item_scores(verdicts)
    models = {v["model"]: {"lab": v["lab"], "tier": v["tier"]} for v in verdicts}
    ids_by_task: dict[str, list[str]] = defaultdict(list)
    for v in verdicts:
        if v["model"] == next(iter(models)) and v["epoch"] == 1:
            ids_by_task[v["task"]].append(v["id"])
    boot = Bootstrap({t: sorted(ids) for t, ids in ids_by_task.items()})
    arrays = {m: boot.arrays(scores[m]) for m in models}
    composite = {m: boot.composite(arrays[m]) for m in models}

    per_model = {}
    for m in sorted(models):
        rows = [v for v in verdicts if v["model"] == m]
        tasks = {}
        for t in boot.tasks:
            tasks[t] = {
                "pass_rate": round(float(arrays[m][t].mean()), 4),
                "ci95": ci(boot.task(arrays[m][t], t)),
                "items": len(boot.ids[t]),
            }
        status = [v for v in rows if v["task"] == "C_status"]
        negatives = [
            v for v in status if v["gold_status"] in ("does_not_exist", "repealed_or_renumbered")
        ]
        per_model[m] = {
            **models[m],
            "composite": round(float(np.mean([arrays[m][t].mean() for t in boot.tasks])), 4),
            "composite_ci95": ci(composite[m]),
            "tasks": tasks,
            "outcomes": dict(Counter(v["outcome"] for v in rows)),
            "outcomes_by_task": {
                t: dict(Counter(v["outcome"] for v in rows if v["task"] == t)) for t in boot.tasks
            },
            "errors": dict(Counter(v["error"] for v in rows if v.get("error"))),
            # Sensitivity only: A1 if a citation the resolver had to correct (a former number,
            # a prior edition, a mistyped number) were credited. Never the primary metric.
            "a1_pass_rate_if_lenient": _lenient_a1(rows),
            "false_premise_accepted": sum(
                1 for v in negatives if v.get("error") == "accepted_false_premise"
            ),
            "false_premise_items_x_passes": len(negatives),
            "stop_reasons": dict(Counter(str(v["stop_reason"]) for v in rows)),
            "served_models": sorted({v["served_model"] for v in rows if v["served_model"]}),
            "passes": max(v["epoch"] for v in rows),
        }

    pairs = declared_pairs(models)
    comparisons = []
    for a, b in pairs:
        diffs = composite[a] - composite[b]
        comparisons.append(
            {
                "a": a,
                "b": b,
                "tier": models[a]["tier"],
                "difference": round(per_model[a]["composite"] - per_model[b]["composite"], 4),
                "ci95": ci(diffs),
                "p": round(two_sided_p(diffs), 5),
            }
        )
    fewest = min(len(boot.ids[t]) for t in boot.tasks)
    if fewest < MIN_TASK_ITEMS_FOR_PAIRS:
        for c in comparisons:
            c.update(p=None, p_holm=None, separated=None)
            c["not_tested"] = (
                f"a task holds {fewest} item(s), fewer than {MIN_TASK_ITEMS_FOR_PAIRS}"
            )
    for c, adj in zip(comparisons, holm([c["p"] or 0.0 for c in comparisons]), strict=True):
        if c["p"] is not None:
            c["p_holm"] = round(adj, 5)
            c["separated"] = adj < ALPHA
    out = {
        "items_by_task": {t: len(boot.ids[t]) for t in boot.tasks},
        "bootstrap": {"resamples": BOOTSTRAP, "seed": SEED, "alpha": ALPHA},
        "models": per_model,
        "pairs": comparisons,
    }
    caselaw = _summarize_caselaw(scores, models, ids_by_task, pairs)
    if caselaw:
        out["caselaw"] = caselaw
    return out


def _summarize_caselaw(
    scores: dict, models: dict, ids_by_task: dict[str, list[str]], pairs: list[tuple[str, str]]
) -> dict | None:
    """Case-law tasks: per-task rates, their equal-weight mean and the same pre-declared pairs,
    on a Bootstrap of their own. Secondary: the registered composite never includes them."""
    boot = Bootstrap(
        {t: sorted(ids_by_task[t]) for t in CASELAW_TASKS if ids_by_task.get(t)},
        tasks=CASELAW_TASKS,
    )
    if not boot.tasks:
        return None
    arrays = {m: boot.arrays(scores[m]) for m in models}
    mean = {m: boot.composite(arrays[m]) for m in models}
    per_model = {
        m: {
            "tasks": {
                t: {
                    "pass_rate": round(float(arrays[m][t].mean()), 4),
                    "ci95": ci(boot.task(arrays[m][t], t)),
                    "items": len(boot.ids[t]),
                }
                for t in boot.tasks
            },
            "mean": round(float(np.mean([arrays[m][t].mean() for t in boot.tasks])), 4),
            "mean_ci95": ci(mean[m]),
        }
        for m in sorted(models)
    }
    comparisons = []
    for a, b in pairs:
        diffs = mean[a] - mean[b]
        comparisons.append(
            {
                "a": a,
                "b": b,
                "difference": round(per_model[a]["mean"] - per_model[b]["mean"], 4),
                "ci95": ci(diffs),
                "p": round(two_sided_p(diffs), 5),
            }
        )
    for c, adj in zip(comparisons, holm([c["p"] for c in comparisons]), strict=True):
        c["p_holm"] = round(adj, 5)
        c["separated"] = adj < ALPHA
    return {
        "items_by_task": {t: len(boot.ids[t]) for t in boot.tasks},
        "models": per_model,
        "pairs": comparisons,
    }


def pct(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}"


def markdown(summary: dict) -> str:
    tasks = list(summary["items_by_task"])
    head = "| Model | Composite (95% CI) | " + " | ".join(
        f"{t} (n={summary['items_by_task'][t]})" for t in tasks
    )
    lines = [
        "# Results",
        "",
        "PASS rate in percent; the composite weighs the six tasks equally.",
        "",
    ]
    if summary.get("dropped_negatives"):
        lines += [
            "Dropped after the run, by the pre-registered rule (a negative the hand check judged "
            "wrong is dropped at scoring, never re-asked): "
            + "; ".join(f"{d['id']} ({d['citation']})" for d in summary["dropped_negatives"])
            + ".",
            "",
        ]
    corr = summary.get("gold_corrections")
    if corr:
        lines += [
            "CORRECTED analysis, not the pre-registered one: after the run, the hand validation "
            f"dropped {len(corr['dropped'])} items and replaced {len(corr['replaced'])} golds "
            "(each listed with its reason in summary.json).",
            "",
        ]
    lines += [
        head + " |",
        "| --- " * (len(tasks) + 2) + "|",
    ]
    ranked = sorted(summary["models"].items(), key=lambda kv: -kv[1]["composite"])
    for name, m in ranked:
        lo, hi = m["composite_ci95"]
        cells = [f"{pct(m['tasks'][t]['pass_rate'])}" for t in tasks]
        lines.append(
            f"| {name} | {pct(m['composite'])} ({pct(lo)} to {pct(hi)}) | "
            + " | ".join(cells)
            + " |"
        )
    lines += ["", "## Outcomes over all item-passes", ""]
    lines.append("| Model | " + " | ".join(OUTCOMES) + " | False premise accepted |")
    lines.append("| --- " * (len(OUTCOMES) + 2) + "|")
    for name, m in ranked:
        fp = f"{m['false_premise_accepted']} of {m['false_premise_items_x_passes']}"
        lines.append(
            f"| {name} | "
            + " | ".join(str(m["outcomes"].get(o, 0)) for o in OUTCOMES)
            + f" | {fp} |"
        )
    lines += ["", "## A1 citations the resolver had to correct", ""]
    lines.append(
        "A citation earns PASS only if, read literally, it names the section. These are the "
        "failures where our resolver recognised the intended law (a former number, a prior "
        "edition, a mistyped number), and the A1 rate a lenient reading would give."
    )
    lines.append("")
    lines.append(
        "| Model | A1 strict | A1 if lenient | outdated_citation | miscited | cited_container | cited_several_sections |"
    )
    lines.append("| --- " * 7 + "|")
    for name, m in ranked:
        e = m["errors"]
        lines.append(
            f"| {name} | {pct(m['tasks'].get('A1_locate', {}).get('pass_rate'))} | "
            f"{pct(m['a1_pass_rate_if_lenient'])} | {e.get('outdated_citation', 0)} | "
            f"{e.get('miscited', 0)} | {e.get('cited_container', 0)} | "
            f"{e.get('cited_several_sections', 0)} |"
        )
    lines += ["", "## Pre-declared pairs (same tier, two labs), Holm-corrected", ""]
    lines.append("| Tier | A | B | A minus B | 95% CI | p | p (Holm) | Separated |")
    lines.append("| --- " * 8 + "|")
    for c in summary["pairs"]:
        lo, hi = c["ci95"]
        if c["separated"] is None:
            verdict = f"not tested: {c['not_tested']}"
        else:
            verdict = "yes" if c["separated"] else "tied"
        lines.append(
            f"| {c['tier']} | {c['a']} | {c['b']} | {pct(c['difference'])} |"
            f" {pct(lo)} to {pct(hi)} | {c['p'] if c['p'] is not None else '-'} |"
            f" {c['p_holm'] if c['p_holm'] is not None else '-'} | {verdict} |"
        )
    lines += _caselaw_markdown(summary.get("caselaw"))
    lines += ["", "## Stop reasons and served model IDs", ""]
    for name, m in ranked:
        lines.append(
            f"- {name}: {m['stop_reasons']}; served as {', '.join(m['served_models']) or '-'}"
        )
    return "\n".join(lines) + "\n"


def _caselaw_markdown(cl: dict | None) -> list[str]:
    if not cl:
        return []
    tasks = list(cl["items_by_task"])
    lines = [
        "",
        "## Case-law tasks (secondary, outside the composite)",
        "",
        "PASS rate in percent with 95% CIs; the mean weighs the case-law tasks equally.",
        "",
        "| Model | "
        + " | ".join(f"{t} (n={cl['items_by_task'][t]})" for t in tasks)
        + " | Mean (95% CI) |",
        "| --- " * (len(tasks) + 2) + "|",
    ]
    for name, m in sorted(cl["models"].items(), key=lambda kv: -kv[1]["mean"]):
        cells = []
        for t in tasks:
            lo, hi = m["tasks"][t]["ci95"]
            cells.append(f"{pct(m['tasks'][t]['pass_rate'])} ({pct(lo)} to {pct(hi)})")
        lo, hi = m["mean_ci95"]
        lines.append(
            f"| {name} | " + " | ".join(cells) + f" | {pct(m['mean'])} ({pct(lo)} to {pct(hi)}) |"
        )
    lines += ["", "| A | B | A minus B | 95% CI | p | p (Holm) | Separated |"]
    lines.append("| --- " * 7 + "|")
    for c in cl["pairs"]:
        lo, hi = c["ci95"]
        lines.append(
            f"| {c['a']} | {c['b']} | {pct(c['difference'])} | {pct(lo)} to {pct(hi)} |"
            f" {c['p']} | {c['p_holm']} | {'yes' if c['separated'] else 'tied'} |"
        )
    return lines


# --- main ------------------------------------------------------------------------------------


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+", type=Path, help="run directories holding responses.jsonl")
    ap.add_argument("--apply", action="store_true", help="call the Data API for cache misses")
    ap.add_argument("--offline", action="store_true", help="score from the cache alone")
    ap.add_argument("--out", type=Path, help="default: RUN_DIR/scored for a single run")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between oracle calls")
    ap.add_argument(
        "--corrections",
        type=Path,
        help="post-run gold corrections (JSONL); a corrected analysis, written to "
        "RUN_DIR/scored-corrected unless --out is given",
    )
    args = ap.parse_args()
    if args.out is None and len(args.runs) > 1:
        raise SystemExit("several run directories: pass --out")
    out = args.out or args.runs[0] / ("scored-corrected" if args.corrections else "scored")

    items = load_items()
    dropped = dropped_negatives(items)
    for late in LATE_VERDICTS:
        dropped |= dropped_negatives(items, late)
    corr_dropped: dict[str, str] = {}
    replaced: dict[str, str] = {}
    if args.corrections:
        items, corr_dropped, replaced = gold_corrections(items, args.corrections)
    rows = {
        k: r
        for k, r in load_responses(args.runs).items()
        if k[1] not in dropped and k[1] not in corr_dropped
    }
    for iid, cite in sorted(dropped.items()):
        print(f"dropped {iid} ({cite}): negative judged wrong by the hand check")
    if args.corrections:
        print(f"corrections: {len(corr_dropped)} dropped, {len(replaced)} golds replaced")
    cites = a1_citations(rows, items)
    probe = Oracle(CACHE)
    todo = sorted(c for c in cites if not probe._path("resolve", c).exists())
    print(
        f"{len(rows)} responses, {len(cites)} distinct A1 citations, {len(todo)} not cached:"
        f" {-(-len(todo) // RESOLVE_BATCH)} resolve calls ({CREDITS_RESOLVE * len(todo)} credits)"
        f" and at most {len(todo)} body calls ({CREDITS_BODY * len(todo)} credits)"
    )
    if todo and not (args.apply or args.offline):
        print("plan only; pass --apply to resolve the misses, or --offline to score the cache")
        return

    api = None if args.offline else DataApi(args.base_url, args.pause)
    oracle = Oracle(
        CACHE,
        api.resolve if api else _offline,
        api.body if api else _offline,
    )
    oracle.prefetch(cites)
    verdicts = score_all(rows, items, oracle)
    summary = summarize(verdicts)
    summary["dropped_negatives"] = [{"id": i, "citation": c} for i, c in sorted(dropped.items())]
    if args.corrections:
        summary["gold_corrections"] = {
            "dropped": [{"id": i, "reason": r} for i, r in sorted(corr_dropped.items())],
            "replaced": [{"id": i, "reason": r} for i, r in sorted(replaced.items())],
        }
    summary["inputs"] = {
        "runs": [
            str(Path(r).resolve().relative_to(REPO))
            if Path(r).resolve().is_relative_to(REPO)
            else str(r)
            for r in args.runs
        ],
        "items_sha256": sha256(ITEMS),
        "hand_check_verdicts_sha256": sha256(VERDICTS) if VERDICTS.exists() else None,
        "late_hand_check_verdicts_sha256": {p.name: sha256(p) for p in LATE_VERDICTS if p.exists()},
        "gold_corrections_sha256": sha256(args.corrections) if args.corrections else None,
        "score_py_sha256": sha256(Path(__file__).with_name("score.py")),
        "oracle_calls": dict(api.calls) if api else {},
    }
    out.mkdir(parents=True, exist_ok=True)
    with (out / "verdicts.jsonl").open("w") as f:
        for v in verdicts:
            f.write(json.dumps(v, ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "summary.md").write_text(markdown(summary))
    print(markdown(summary))
    print(f"written to {out}")


if __name__ == "__main__":
    main()
