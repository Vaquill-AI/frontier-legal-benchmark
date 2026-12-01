import pytest

from scripts.benchmarks.frontier_lab.hard.grade_publaw import grade

ITEM = {"gold": {"answer": "Pub. L. 110-275", "congress": 110, "law": 275}}


@pytest.mark.parametrize(
    "ans",
    [
        "Pub. L. 110-275",
        "Public Law 110-275",
        "P.L. 110-275",
        "PL 110-275",
        "110-275",
        "Pub. L. No. 110-275",
        "pub. l. 110-275",
        " Public Law 110-275. ",
    ],
)
def test_pass(ans):
    assert grade(ITEM, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans",
    [
        "Pub. L. 110-276",
        "Pub. L. 111-275",
        "122 Stat. 2494",
        "110-27",
        "Pub. L. 110-2750",
        "the Medicare Act",
        "Pub. L. 110-275 and Pub. L. 110-276",
        "",
    ],
)
def test_fail(ans):
    assert grade(ITEM, {"answer": ans}) == "FAIL"


def test_abstain():
    assert grade(ITEM, {"answer": None}) == "ABSTAIN"


@pytest.mark.parametrize(
    "parsed", [None, {}, {"x": 1}, {"answer": 110275}, {"answer": ["110-275"]}, "110-275"]
)
def test_format_error(parsed):
    assert grade(ITEM, parsed) == "FORMAT_ERROR"
