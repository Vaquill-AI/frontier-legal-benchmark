"""Score the hard-to-look-up test from published files, with or without answer-key corrections.

Written after the test, for this repository. The locked scorer (`score_hard.py`) reads the full
question file, which holds the secret questions and is not published. This wrapper uses the same
graders and the same scoring function, on any question file and any answer files:

    python -m scripts.benchmarks.frontier_lab.hard.score_files \
        hard-to-look-up/data/items.public.jsonl hard-to-look-up/data/responses.public.jsonl

Add `--corrections hard-to-look-up/data/gold_corrections.public.jsonl` for the corrected scoring.
Answers to questions not in the question file are skipped, so the public files give public-only
scores. The published summaries cover every question, secret ones included.

Correction rows: {"id", "action", ...} where action is
  replace_gold  use row["gold"] as the answer key
  add_accept    add row["accept"] to the answer key's list of accepted equivalents
  remove        drop the question from scoring
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from scripts.benchmarks.frontier_lab.hard.score_hard import grade_row, score_model


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def apply_corrections(items: dict[str, dict], corrections: list[dict]) -> dict[str, dict]:
    items = json.loads(json.dumps(items))
    for c in corrections:
        if c["id"] not in items:
            continue
        if c["action"] == "remove":
            del items[c["id"]]
        elif c["action"] == "replace_gold":
            items[c["id"]]["gold"] = c["gold"]
        elif c["action"] == "add_accept":
            items[c["id"]]["gold"].setdefault("accept", []).extend(c["accept"])
        else:
            raise ValueError(f"unknown action {c['action']}")
    return items


def score_files(
    items: dict[str, dict], response_files: list[Path]
) -> tuple[dict, list[dict]]:
    per_model: dict[str, list[tuple[str, str]]] = defaultdict(list)
    rows = []
    for f in response_files:
        for row in read_jsonl(f):
            it = items.get(row["id"])
            if it is None:
                continue
            out = grade_row(it, row)
            per_model[row["model"]].append((row["id"], out))
            rows.append(
                {"id": row["id"], "epoch": row.get("epoch"), "model": row["model"], "outcome": out}
            )
    return {m: score_model(items, g) for m, g in sorted(per_model.items())}, rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("items")
    ap.add_argument("responses", nargs="+")
    ap.add_argument("--corrections", action="append", default=[])
    ap.add_argument("--out")
    args = ap.parse_args()
    items = {r["id"]: r for r in read_jsonl(Path(args.items))}
    for c in args.corrections:
        items = apply_corrections(items, read_jsonl(Path(c)))
    summary, rows = score_files(items, [Path(p) for p in args.responses])
    print(json.dumps(summary, indent=1))
    if args.out:
        o = Path(args.out)
        o.mkdir(parents=True, exist_ok=True)
        (o / "grades.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (o / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
