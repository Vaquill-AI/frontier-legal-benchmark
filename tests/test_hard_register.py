"""Tests for the H6 register grader."""

import pytest

from scripts.benchmarks.frontier_lab.hard.grade_register import (
    grade,
    norm_id,
    parse_date,
    parse_time,
)


def item(kind, answer, **extra):
    return {"gold": {"kind": kind, "answer": answer, **extra}}


@pytest.mark.parametrize(
    "ans",
    [
        "June 1, 2024",
        "2024-06-01",
        "6/1/2024",
        "Jun. 1, 2024",
        "Saturday, June 1st, 2024",
        "1 June 2024",
        "June 1, 2024 at 9:00 a.m.",
    ],
)
def test_date_variants_pass(ans):
    assert grade(item("date", "June 1, 2024"), {"answer": ans}) == "PASS"


def test_date_wrong_and_unparseable():
    g = item("date", "June 1, 2024")
    assert grade(g, {"answer": "June 2, 2024"}) == "FAIL"
    assert grade(g, {"answer": "next summer"}) == "FAIL"
    assert grade(g, {"answer": "13/45/2024"}) == "FAIL"


def test_abstain_and_format():
    g = item("date", "June 1, 2024")
    assert grade(g, {"answer": None}) == "ABSTAIN"
    assert grade(g, {"answer": "  "}) == "ABSTAIN"
    assert grade(g, None) == "FORMAT_ERROR"
    assert grade(g, {"x": 1}) == "FORMAT_ERROR"
    assert grade(g, {"answer": 5}) == "FORMAT_ERROR"


def test_alt_printed_date():
    g = item("date", "February 22, 2027", alt=["Feb. 22, 2027"])
    assert grade(g, {"answer": "Feb 22, 2027"}) == "PASS"


@pytest.mark.parametrize("ans", ["9:00 a.m.", "9 am", "9:00 AM", "09:00"])
def test_time_variants_pass(ans):
    assert grade(item("time", "9:00 a.m."), {"answer": ans}) == "PASS"


def test_time_wrong_ampm():
    assert grade(item("time", "9:00 a.m."), {"answer": "9:00 p.m."}) == "FAIL"
    assert parse_time("noon") == (12, 0)
    assert parse_time("1:30 p.m.") == (13, 30)


@pytest.mark.parametrize(
    "gold,ans,res",
    [
        ("24-12-004", "WSR 24-12-004", "PASS"),
        ("24-12-004", "24 12 004", "FAIL"),
        ("ENV-46-26-00004-P", "i.d. no. env-46-26-00004-p", "PASS"),
        ("ENV-46-26-00004-P", "ENV-46-26-00004-A", "FAIL"),
        ("R-04899", "Revisor's ID Number R-4899", "PASS"),
        ("R-04899", "R-04898", "FAIL"),
        ("28-9066-41760", "CAH docket number 28-9066-41760", "PASS"),
        ("R22-6990", "VA.R. Doc. No. R22-6990", "PASS"),
        ("R22-6990", "R22-6991", "FAIL"),
    ],
)
def test_ids(gold, ans, res):
    assert grade(item("id", gold), {"answer": ans}) == res


def test_norm_and_parse_helpers():
    assert norm_id(" W S R 1-2-3 ") == "1-2-3"
    assert parse_date("no date") is None
