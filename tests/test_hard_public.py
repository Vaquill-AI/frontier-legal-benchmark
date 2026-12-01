"""Checks on the published files of the hard-to-look-up test (written after the test)."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.benchmarks.frontier_lab.hard import score_files, score_hard

H = Path(__file__).resolve().parents[1] / "hard-to-look-up"


def _items() -> dict[str, dict]:
    rows = score_files.read_jsonl(H / "data/items.public.jsonl")
    return {r["id"]: r for r in rows}


def _gold_answer(it: dict) -> str:
    g = it["gold"]
    if it["task"] == "H7_overruled":
        return g["answer_cites"][0]
    if it["task"] == "H4_frdoc":
        return g["citation"]
    return g["answer"]


def test_public_file_is_public_only():
    items = _items()
    assert len(items) == 525
    assert all(it["split"] == "public" for it in items.values())


def test_every_public_answer_key_grades_right():
    for it in _items().values():
        row = {"completion": json.dumps({"answer": _gold_answer(it)})}
        assert score_hard.grade_row(it, row) == "PASS", it["id"]


def test_published_answers_cover_only_public_questions():
    ids = set(_items())
    for name in ("responses.public.jsonl", "responses_search.public.jsonl"):
        rows = score_files.read_jsonl(H / "data" / name)
        assert rows and {r["id"] for r in rows} <= ids


def test_corrections_apply():
    items = _items()
    fixed = score_files.apply_corrections(
        items, score_files.read_jsonl(H / "data/gold_corrections.public.jsonl")
    )
    it = fixed["H3_publaw-0065"]
    assert score_hard.grade_row(it, {"completion": '{"answer": "Pub. L. 104-208"}'}) == "PASS"
    it = fixed["H9_agency-0177"]
    row = {"completion": '{"answer": "Attorney General, Department of Justice"}'}
    assert score_hard.grade_row(it, row) == "PASS"
    assert items["H3_publaw-0065"]["gold"]["law"] == 171  # the input is not changed
