"""Invariants of the locked hard-to-look-up test (round 3) and its combined scorer."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from scripts.benchmarks.frontier_lab.hard import assemble, score_hard

LOCKED = assemble.OUT
pytestmark = pytest.mark.skipif(
    not (LOCKED / "items_all.jsonl").exists(), reason="round 3 not assembled"
)


def _items() -> list[dict]:
    return [json.loads(x) for x in (LOCKED / "items_all.jsonl").read_text().splitlines() if x]


def _gold_answer(it: dict) -> str:
    g = it["gold"]
    if it["task"] == "H7_overruled":
        return g["answer_cites"][0]
    if it["task"] == "H4_frdoc":
        return g["citation"]
    return g["answer"]


def test_counts_match_targets():
    items = _items()
    assert len(items) == sum(sum(q.values()) for q in assemble.TARGETS.values()) == 750
    got = Counter((it["task"].split("_", 1)[1], it["stratum"]) for it in items)
    for kind, quota in assemble.TARGETS.items():
        for s, n in quota.items():
            assert got[(kind, s)] == n, (kind, s)
    assert len({it["id"] for it in items}) == 750


def test_secret_share_per_stratum():
    by = Counter()
    sec = Counter()
    for it in _items():
        k = (it["task"], it["stratum"])
        by[k] += 1
        sec[k] += it["split"] == "secret"
    for k, n in by.items():
        assert sec[k] == round(n * assemble.SECRET_SHARE), k


def test_dropped_types_absent_and_prompts_normalized():
    for it in _items():
        p = it["prompt"]
        assert "–" not in p and "—" not in p
        if it["task"] == "H9_agency":
            assert it["gold"]["type"] != "disposition"
        if it["task"] == "H7_overruled":
            assert it["meta"]["kind"] == "overruled"
            assert p.startswith("Which later decision of the Supreme Court")
            assert "not overruled" not in p
            assert it["meta"]["case_cite"] not in ("163 U.S. 537", "285 U.S. 393")
        if it["task"] == "P_past":
            assert "annual edition" not in p
            if it["meta"]["corpus"] == "cfr":
                assert "revised as of" in p
            else:
                assert "2012 Edition, Supplement III" in p


def test_run_items_and_public_file_agree_with_full_file():
    items = {it["id"]: it for it in _items()}
    run = [json.loads(x) for x in (LOCKED / "run_items.jsonl").read_text().splitlines() if x]
    assert [r["id"] for r in run] == sorted(items, key=lambda i: (items[i]["task"], i))
    assert all(r["prompt"] == items[r["id"]]["prompt"] for r in run)
    public = [json.loads(x) for x in (LOCKED / "items_public.jsonl").read_text().splitlines() if x]
    assert all(p["split"] == "public" for p in public)
    assert len(public) == sum(it["split"] == "public" for it in items.values())


def test_search_sample():
    ids = (LOCKED / "search_ids.txt").read_text().split()
    items = {it["id"]: it for it in _items()}
    assert len(ids) == len(set(ids)) == assemble.SEARCH_N
    assert set(ids) <= set(items)
    first7 = {items[i]["task"] for i in ids[:7]}
    assert len(first7) == 7  # interleaved: any prefix covers every kind


def test_scorer_gold_passes_null_abstains():
    items = {it["id"]: it for it in _items()}
    for it in items.values():
        row = {"completion": json.dumps({"answer": _gold_answer(it)})}
        assert score_hard.grade_row(it, row) == "PASS", it["id"]
        assert score_hard.grade_row(it, {"completion": '{"answer": null}'}) == "ABSTAIN"
        assert score_hard.grade_row(it, {"completion": "no json here"}) == "FORMAT_ERROR"
        assert score_hard.grade_row(it, {"error": "x", "completion": None}) == "ERROR"


def test_score_model_equal_weight_per_kind():
    items = {it["id"]: it for it in _items()}
    graded = [(i, "PASS" if it["task"] == "P_past" else "FAIL") for i, it in items.items()]
    s = score_hard.score_model(items, graded)
    assert s["by_kind"]["P_past"] == 100.0
    assert s["score"] == pytest.approx(100 / 7, abs=0.06)
