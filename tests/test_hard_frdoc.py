import pytest

from scripts.benchmarks.frontier_lab.hard.grade_frdoc import grade

ITEM = {
    "gold": {"volume": 83, "start_page": 11136, "end_page": 11139, "document_number": "2018-05063"}
}


@pytest.mark.parametrize(
    "ans",
    [
        "83 FR 11136",
        "83 Fed. Reg. 11136",
        "83 FR 11,136",
        "83 F.R. 11136",
        "83 FR 11138",
        "83 FR 11139",
        "83 Fed. Reg. 11,139",
        "2018-05063",
        "FR Doc. 2018-05063",
        "83 FR 11136 (2018-05063)",
    ],
)
def test_pass(ans):
    assert grade(ITEM, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans", ["84 FR 11136", "83 FR 11135", "83 FR 11140", "2018-05064", "83 FR 1113"]
)
def test_fail(ans):
    assert grade(ITEM, {"answer": ans}) == "FAIL"


def test_abstain():
    assert grade(ITEM, {"answer": None}) == "ABSTAIN"
    assert grade(ITEM, {"answer": "  "}) == "ABSTAIN"


@pytest.mark.parametrize(
    "parsed", [None, {}, {"x": 1}, {"answer": 83}, {"answer": "unknown rule"}, ["83 FR 11136"]]
)
def test_format_error(parsed):
    assert grade(ITEM, parsed) == "FORMAT_ERROR"
