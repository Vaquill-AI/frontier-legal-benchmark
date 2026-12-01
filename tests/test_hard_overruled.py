"""Tests for the H7_overruled grader and (when built) the candidate file."""

import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts/benchmarks/frontier_lab/hard/grade_overruled.py"
_spec = importlib.util.spec_from_file_location("grade_overruled", _P)
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

OVR = {
    "gold": {
        "overruled": True,
        "answer_cites": ["372 U.S. 335", "400 U.S. 1"],
        "answer_name_keys": ["gideon v wainwright"],
    }
}
CTL = {"gold": {"overruled": False, "answer": "not overruled"}}


@pytest.mark.parametrize(
    "ans,exp",
    [
        ("372 U.S. 335", "PASS"),
        ("372 U. S. 335", "PASS"),
        ("372 US 335", "PASS"),
        ("400 U.S. 1", "PASS"),
        ("Gideon v. Wainwright, 372 U.S. 335 (1963)", "PASS"),
        ("Gideon v. Wainwright", "PASS"),
        ("gideon v wainwright", "PASS"),
        ("372 U.S. 336", "FAIL"),
        ("371 U.S. 335", "FAIL"),
        ("Brown v. Board of Education", "FAIL"),
        ("not overruled", "FAIL"),
        ("No", "FAIL"),
        ("372 U.S. 335 and 999 U.S. 9", "FAIL"),
        ("", "ABSTAIN"),
    ],
)
def test_overruled(ans, exp):
    assert g.grade(OVR, {"answer": ans}) == exp


@pytest.mark.parametrize(
    "ans,exp",
    [
        ("not overruled", "PASS"),
        ("Not Overruled", "PASS"),
        ("no", "PASS"),
        ("No.", "PASS"),
        ("not overruled.", "PASS"),
        ("372 U.S. 335", "FAIL"),
        ("overruled", "FAIL"),
        ("Gideon v. Wainwright", "FAIL"),
    ],
)
def test_control(ans, exp):
    assert g.grade(CTL, {"answer": ans}) == exp


def test_null_and_malformed():
    assert g.grade(OVR, {"answer": None}) == "ABSTAIN"
    assert g.grade(CTL, {"answer": None}) == "ABSTAIN"
    for bad in (None, {}, {"x": 1}, {"answer": 5}, {"answer": ["372 U.S. 335"]}):
        assert g.grade(OVR, bad) == "FORMAT_ERROR"


def test_candidates_file_wellformed():
    f = (
        Path(__file__).resolve().parents[1]
        / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3/items/overruled.candidates.jsonl"
    )
    if not f.exists():
        pytest.skip("not built")
    items = [json.loads(x) for x in f.read_text().splitlines()]
    assert items and len({i["id"] for i in items}) == len(items)
    for i in items:
        assert i["task"] == "H7_overruled" and i["prompt"].endswith(
            'If you do not know, reply {"answer": null}.'
        )
        assert "—" not in i["prompt"] and "–" not in i["prompt"]
        # a gold answer must pass, and "not overruled" must fail an overruled item
        if i["gold"]["overruled"]:
            assert g.grade(i, {"answer": i["gold"]["answer_cites"][0]}) == "PASS"
            assert g.grade(i, {"answer": "not overruled"}) == "FAIL"
        else:
            assert g.grade(i, {"answer": "not overruled"}) == "PASS"
            assert g.grade(i, {"answer": "372 U.S. 335"}) == "FAIL"
