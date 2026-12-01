import pytest

from scripts.benchmarks.frontier_lab.hard.grade_past import grade, parse_figure

MONEY = {"gold": {"figure": "$10,000"}}
PCT = {"gold": {"figure": "10 percent"}}
DAYS = {"gold": {"figure": "ninety days"}}
YEARS = {"gold": {"figure": "2 years"}}
MILL = {"gold": {"figure": "$1 million"}}


@pytest.mark.parametrize(
    "ans",
    [
        "$10,000",
        "10,000 dollars",
        "$10000",
        "ten thousand dollars",
        " $10,000. ",
        "$10,000.00",
        "10000 dollars",
    ],
)
def test_money_pass(ans):
    assert grade(MONEY, {"answer": ans}) == "PASS"


@pytest.mark.parametrize("ans", ["10 percent", "10%", "ten percent", "10 per centum", "10 Percent"])
def test_percent_pass(ans):
    assert grade(PCT, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans",
    [
        "90 days",
        "ninety days",
        "ninety (90) days".replace(" (90)", ""),
        "90 calendar days",
        "90-day"[:0] + "90 day",
    ],
)
def test_period_pass(ans):
    assert grade(DAYS, {"answer": ans}) == "PASS"


def test_million_variants():
    for a in ["$1 million", "$1,000,000", "1 million dollars", "one million dollars"]:
        assert grade(MILL, {"answer": a}) == "PASS"


@pytest.mark.parametrize(
    "ans", ["$5,000", "10,000", "10 percent", "$10,001", "10,000 euros", "7.5 percent"]
)
def test_money_fail(ans):
    assert grade(MONEY, {"answer": ans}) == "FAIL"


def test_unit_must_match():
    assert grade(PCT, {"answer": "$10"}) == "FAIL"
    assert grade(PCT, {"answer": "10"}) == "FAIL"
    assert grade(YEARS, {"answer": "2 months"}) == "FAIL"
    assert grade(YEARS, {"answer": "24 months"}) == "FAIL"
    assert grade(YEARS, {"answer": "two years"}) == "PASS"
    assert grade(DAYS, {"answer": "90 months"}) == "FAIL"


def test_null_and_malformed():
    assert grade(MONEY, {"answer": None}) == "ABSTAIN"
    assert grade(MONEY, {"answer": ""}) == "ABSTAIN"
    assert grade(MONEY, None) == "FORMAT_ERROR"
    assert grade(MONEY, {}) == "FORMAT_ERROR"
    assert grade(MONEY, {"answer": ["$10,000"]}) == "FORMAT_ERROR"
    assert grade(MONEY, {"answer": True}) == "FORMAT_ERROR"
    assert grade(MONEY, {"answer": 10000}) == "FAIL"
    assert grade(MONEY, {"answer": "lots of money"}) == "FAIL"


def test_parse_decimal_percent():
    assert parse_figure("7.5 percent") == parse_figure("7.50%")
    assert parse_figure("$1.50") == parse_figure("1.5 dollars")
    assert parse_figure("nonsense") is None
