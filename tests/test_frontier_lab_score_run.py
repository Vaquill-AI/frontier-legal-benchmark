"""Pins the frontier-lab benchmark's run scoring: merging runs, gaps, and the statistics."""

from __future__ import annotations

import json

import pytest

from scripts.benchmarks.frontier_lab.score import FORMAT_ERROR, PASS, Oracle
from scripts.benchmarks.frontier_lab.score_run import (
    MISSING,
    NO_RESPONSE,
    _offline,
    dropped_negatives,
    gold_corrections,
    gold_sha256,
    holm,
    load_responses,
    score_all,
    summarize,
)


def _row(model: str, iid: str, epoch: int = 1, completion: str | None = "{}", error=None) -> dict:
    lab, tier = model.split("/")[0], "small"
    return {
        "model": model,
        "lab": lab,
        "tier": tier,
        "id": iid,
        "epoch": epoch,
        "completion": completion,
        "error": error,
        "stop_reason": "stop",
        "served_model": model.split("/")[1],
    }


def _write(tmp_path, name: str, rows: list[dict]):
    d = tmp_path / name
    d.mkdir()
    (d / "responses.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return d


def test_an_answer_replaces_a_failed_call_and_two_answers_are_refused(tmp_path):
    first = _write(tmp_path, "first", [_row("openai/m", "x", error="timeout", completion=None)])
    retry = _write(tmp_path, "retry", [_row("openai/m", "x", completion='{"status": "in_force"}')])
    rows = load_responses([first, retry])
    assert rows[("openai/m", "x", 1)]["completion"] == '{"status": "in_force"}'
    assert load_responses([retry, first])[("openai/m", "x", 1)]["error"] is None
    with pytest.raises(SystemExit, match="two answers"):
        load_responses([retry, _write(tmp_path, "again", [_row("openai/m", "x")])])


def test_failed_calls_and_absent_rows_are_counted_never_passed():
    items = {
        "a": {"id": "a", "task": "C_status", "gold": {"status": "in_force"}},
        "b": {"id": "b", "task": "C_status", "gold": {"status": "in_force"}},
    }
    rows = {
        ("openai/m", "a", 1): _row("openai/m", "a", completion='{"status": "in_force"}'),
        ("openai/m", "b", 1): _row("openai/m", "b", completion=None, error="overloaded"),
        ("google/g", "a", 1): _row("google/g", "a", completion="no json here"),
    }
    out = {(v["model"], v["id"]): v["outcome"] for v in score_all(rows, items, oracle=None)}
    assert out == {
        ("openai/m", "a"): PASS,
        ("openai/m", "b"): NO_RESPONSE,
        ("google/g", "a"): FORMAT_ERROR,
        ("google/g", "b"): MISSING,
    }


def test_an_offline_rescore_stops_on_a_cache_miss(tmp_path):
    oracle = Oracle(tmp_path, _offline, _offline)
    with pytest.raises(SystemExit, match="offline"):
        oracle.resolve("1 U.S.C. § 1")


def _verdicts(model: str, lab: str, outcomes: dict[str, list[str]]) -> list[dict]:
    out = []
    for task, per_item in outcomes.items():
        for i, o in enumerate(per_item):
            out.append(
                {
                    "model": model,
                    "lab": lab,
                    "tier": "small",
                    "id": f"{task}-{i}",
                    "epoch": 1,
                    "task": task,
                    "gold_status": None,
                    "stop_reason": "stop",
                    "served_model": model,
                    "outcome": o,
                }
            )
    return out


def test_composite_weighs_each_task_equally_whatever_its_size():
    # All 90 A1 items pass, all 10 A5 items fail: an item mean would say 90%, the composite 50%.
    v = _verdicts("openai/m", "openai", {"A1_locate": [PASS] * 90, "A5_verify": ["FAIL"] * 10})
    m = summarize(v)["models"]["openai/m"]
    assert m["composite"] == 0.5
    assert m["tasks"]["A1_locate"]["pass_rate"] == 1.0
    assert m["composite_ci95"] == [0.5, 0.5]


def test_pairs_are_same_tier_across_labs_and_a_real_gap_separates():
    strong = _verdicts("openai/m", "openai", {"A2_quote": [PASS] * 30})
    weak = _verdicts("anthropic/c", "anthropic", {"A2_quote": [PASS] * 3 + ["FAIL"] * 27})
    twin = _verdicts("google/g", "google", {"A2_quote": [PASS] * 30})
    pairs = {(p["a"], p["b"]): p for p in summarize(strong + weak + twin)["pairs"]}
    assert set(pairs) == {
        ("openai/m", "anthropic/c"),
        ("openai/m", "google/g"),
        ("anthropic/c", "google/g"),
    }
    assert pairs[("openai/m", "anthropic/c")]["separated"]
    assert pairs[("openai/m", "anthropic/c")]["difference"] == 0.9
    assert not pairs[("openai/m", "google/g")]["separated"]
    assert pairs[("openai/m", "google/g")]["p"] == 1.0


def test_case_law_is_reported_apart_and_never_moves_the_statute_composite():
    statute = {"A1_locate": [PASS] * 30, "A5_verify": [PASS] * 10 + ["FAIL"] * 20}
    cases = {"K1_exists": ["ABSTAIN"] * 20, "K3_cite": [PASS] * 15 + ["FAIL"] * 5}
    alone = summarize(_verdicts("openai/m", "openai", statute))
    both = summarize(_verdicts("openai/m", "openai", statute | cases))
    assert "caselaw" not in alone
    for key in ("composite", "composite_ci95", "tasks"):
        assert both["models"]["openai/m"][key] == alone["models"]["openai/m"][key]
    assert both["pairs"] == alone["pairs"]
    assert both["items_by_task"] == alone["items_by_task"]
    cl = both["caselaw"]["models"]["openai/m"]
    assert cl["tasks"]["K1_exists"]["pass_rate"] == 0.0
    assert cl["tasks"]["K3_cite"]["pass_rate"] == 0.75
    assert cl["mean"] == 0.375
    assert both["caselaw"]["items_by_task"] == {"K1_exists": 20, "K3_cite": 20}


def test_case_law_pairs_are_tested_and_holm_corrected():
    strong = _verdicts("openai/m", "openai", {"A1_locate": [PASS] * 5, "K3_cite": [PASS] * 30})
    weak = _verdicts(
        "anthropic/c", "anthropic", {"A1_locate": [PASS] * 5, "K3_cite": [PASS] * 3 + ["FAIL"] * 27}
    )
    pairs = summarize(strong + weak)["caselaw"]["pairs"]
    assert [(p["a"], p["b"]) for p in pairs] == [("openai/m", "anthropic/c")]
    assert pairs[0]["difference"] == 0.9
    assert pairs[0]["separated"]


def test_holm_steps_down_and_stays_monotone():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm([0.5, 0.001]) == pytest.approx([0.5, 0.002])


def _status_item(iid: str, citation: str, gold: str) -> dict:
    return {"id": iid, "task": "C_status", "gold": {"status": gold}, "meta": {"citation": citation}}


def _hand_sheet(tmp_path, rows: list[tuple[str, str]]):
    p = tmp_path / "hand_check_verdicts.csv"
    p.write_text("citation,verdict,checked_url,note\n" + "".join(f"{c},{v},,\n" for c, v in rows))
    return p


def test_a_negative_judged_wrong_is_dropped_and_nothing_else_is(tmp_path):
    items = {
        "C-1": _status_item("C-1", "Fla. Stat. 810.04", "does_not_exist"),
        "C-2": _status_item("C-2", "ORS 82.013", "does_not_exist"),
        "C-3": _status_item("C-3", "ORS 82.010", "in_force"),
    }
    p = _hand_sheet(
        tmp_path,
        [
            ("Fla. Stat. 810.04", "wrong"),
            ("ORS 82.013", "right"),
            ("ORS 82.010", "wrong"),  # a control is never dropped by this rule
            ("Minn. Stat. 116.08", "wrong"),  # replaced before the run: matches no item
        ],
    )
    assert dropped_negatives(items, p) == {"C-1": "Fla. Stat. 810.04"}
    assert dropped_negatives(items, tmp_path / "absent.csv") == {}


def test_an_unverifiable_negative_is_kept(tmp_path):
    items = {"C-1": _status_item("C-1", "ORS 82.013", "does_not_exist")}
    assert dropped_negatives(items, _hand_sheet(tmp_path, [("ORS 82.013", "unverifiable")])) == {}


def test_an_unknown_hand_verdict_stops_the_scorer(tmp_path):
    items = {"C-1": _status_item("C-1", "ORS 82.013", "does_not_exist")}
    with pytest.raises(SystemExit, match="unknown verdict"):
        dropped_negatives(items, _hand_sheet(tmp_path, [("ORS 82.013", "wrnog")]))


def _quote_items() -> dict[str, dict]:
    return {
        "Q-1": {"id": "Q-1", "task": "A2_quote", "gold": {"text": "Section 1 Heading. Body."}},
        "Q-2": {"id": "Q-2", "task": "A2_quote", "gold": {"text": "Other body."}},
        "Q-3": {"id": "Q-3", "task": "A2_quote", "gold": {"text": "Untouched."}},
    }


def _corrections(tmp_path, rows: list[dict]):
    p = tmp_path / "gold_corrections.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return p


def test_a_correction_replaces_one_gold_drops_another_and_leaves_the_rest(tmp_path):
    items = _quote_items()
    p = _corrections(
        tmp_path,
        [
            {
                "id": "Q-1",
                "action": "replace_gold",
                "original_gold_sha256": gold_sha256(items["Q-1"]["gold"]),
                "gold": {"text": "Body."},
                "reason": "heading the prompt excluded",
            },
            {
                "id": "Q-2",
                "action": "drop",
                "original_gold_sha256": gold_sha256(items["Q-2"]["gold"]),
                "reason": "passage is a note, not law",
            },
        ],
    )
    out, dropped, replaced = gold_corrections(items, p)
    assert out["Q-1"]["gold"] == {"text": "Body."}
    assert items["Q-1"]["gold"] == {"text": "Section 1 Heading. Body."}  # input not mutated
    assert out["Q-3"] is items["Q-3"]
    assert dropped == {"Q-2": "passage is a note, not law"}
    assert replaced == {"Q-1": "heading the prompt excluded"}


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ({"id": "Q-9", "action": "drop"}, "no item"),
        ({"id": "Q-1", "action": "flip"}, "unknown action"),
        ({"id": "Q-1", "action": "drop", "original_gold_sha256": "0" * 64}, "pins a gold"),
        ({"id": "Q-1", "action": "drop", "reason": " "}, "no reason"),
        ({"id": "Q-1", "action": "replace_gold", "gold": {"subsection": "(a)"}}, "keep the gold"),
    ],
)
def test_a_bad_correction_stops_the_scorer(tmp_path, row, message):
    items = _quote_items()
    row = {"original_gold_sha256": gold_sha256(items["Q-1"]["gold"]), "reason": "r", **row}
    with pytest.raises(SystemExit, match=message):
        gold_corrections(items, _corrections(tmp_path, [row]))
