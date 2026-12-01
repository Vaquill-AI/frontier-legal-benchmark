import pytest

from scripts.benchmarks.frontier_lab.hard.grade_agency import accept_variants, grade

DISP = {"gold": {"type": "disposition", "answer": "affirm"}}
DATE = {"gold": {"type": "date", "answer": "2026-09-01"}}
_ADDR = "Acting General Counsel, General Services Administration"
ADDR = {"gold": {"type": "addressee", "answer": _ADDR, "accept": accept_variants(_ADDR)}}


@pytest.mark.parametrize("ans", ["affirm", "Affirm", "  AFFIRM "])
def test_disposition_pass(ans):
    assert grade(DISP, {"answer": ans}) == "PASS"


@pytest.mark.parametrize("ans", ["reverse", "affirmed", "affirm in part", "deny", "vacate"])
def test_disposition_fail(ans):
    assert grade(DISP, {"answer": ans}) == "FAIL"


@pytest.mark.parametrize(
    "ans",
    [
        "2026-09-01",
        "September 1, 2026",
        "Sept"[:0] + "September 01, 2026",
        "1 September 2026",
        "9/1/2026",
        "September 1st, 2026",
        "2026-9-1",
    ],
)
def test_date_pass(ans):
    assert grade(DATE, {"answer": ans}) == "PASS"


@pytest.mark.parametrize("ans", ["2026-09-02", "September 2, 2026", "9/2/2026", "2025-09-01"])
def test_date_fail(ans):
    assert grade(DATE, {"answer": ans}) == "FAIL"


@pytest.mark.parametrize("ans", ["not a date", "sometime in September", "2026-13-01"])
def test_date_format_error(ans):
    assert grade(DATE, {"answer": ans}) == "FORMAT_ERROR"


@pytest.mark.parametrize(
    "ans",
    [
        "Acting General Counsel, General Services Administration",
        "the Acting General Counsel, General Services Administration",
        "General Counsel, General Services Administration",
        "General Services Administration, Acting General Counsel",
        "Acting General Counsel of the General Services Administration",
        "ACTING GENERAL COUNSEL, GENERAL SERVICES ADMINISTRATION.",
    ],
)
def test_addressee_pass(ans):
    assert grade(ADDR, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans",
    [
        "General Counsel, Department of Education",
        "Attorney General",
        "General Services Administration",
    ],
)
def test_addressee_fail(ans):
    assert grade(ADDR, {"answer": ans}) == "FAIL"


def test_dept_abbreviation():
    a = "General Counsel, Department of Commerce"
    item = {"gold": {"type": "addressee", "answer": a, "accept": accept_variants(a)}}
    assert grade(item, {"answer": "General Counsel, Dept. of Commerce"}) == "PASS"


@pytest.mark.parametrize("item", [DISP, DATE, ADDR])
def test_abstain(item):
    assert grade(item, {"answer": None}) == "ABSTAIN"
    assert grade(item, {"answer": "  "}) == "ABSTAIN"


@pytest.mark.parametrize("parsed", [None, {}, {"x": 1}, {"answer": 5}, ["affirm"], "affirm"])
def test_format_error(parsed):
    assert grade(DISP, parsed) == "FORMAT_ERROR"
