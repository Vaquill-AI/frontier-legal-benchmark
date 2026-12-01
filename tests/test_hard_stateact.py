import pytest

from scripts.benchmarks.frontier_lab.hard.grade_stateact import grade

WA = {
    "gold": {"state": "WA", "year": 2011, "chapter": "166", "answer": "Laws of 2011, chapter 166"}
}
MN = {
    "gold": {
        "state": "MN",
        "year": 2019,
        "chapter": "50",
        "answer": "2019 Minnesota Session Laws, chapter 50",
    }
}
FL = {
    "gold": {
        "state": "FL",
        "year": 2023,
        "chapter": "2023-15",
        "answer": "Laws of Florida, chapter 2023-15",
    }
}


@pytest.mark.parametrize(
    "ans",
    [
        "Laws of 2011, chapter 166",
        "2011 c 166",
        "chapter 166, Laws of 2011",
        "Laws 2011, ch. 166",
        "2011 c 166 s 1",
        "Chapter 166, Laws of 2011.",
        " 2011 c 166 ",
    ],
)
def test_wa_pass(ans):
    assert grade(WA, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans",
    [
        "Laws of 2011, chapter 167",
        "Laws of 2010, chapter 166",
        "2007 c 79",
        "HB 1188",
        "2011 HB 1188",
        "Laws of 2011, chapter 166 and chapter 336",
        "2011 1st sp.s. c 166",
        "chapter 166",
        "2011",
        "",
    ],
)
def test_wa_fail(ans):
    assert grade(WA, {"answer": ans}) == "FAIL"


@pytest.mark.parametrize(
    "ans",
    [
        "2019 Minnesota Session Laws, chapter 50",
        "Laws 2019, ch. 50",
        "2019 c 50",
        "Chapter 50, Laws of 2019",
    ],
)
def test_mn_pass(ans):
    assert grade(MN, {"answer": ans}) == "PASS"


@pytest.mark.parametrize("ans", ["2019 c 5", "2018 c 50", "1Sp2019 c 50", "2019 c 500", "HF 1234"])
def test_mn_fail(ans):
    assert grade(MN, {"answer": ans}) == "FAIL"


@pytest.mark.parametrize(
    "ans",
    [
        "Laws of Florida, chapter 2023-15",
        "Ch. 2023-15, Laws of Fla.",
        "2023-15",
        "chapter 2023–15",
        "Chapter 2023-15",
    ],
)
def test_fl_pass(ans):
    assert grade(FL, {"answer": ans}) == "PASS"


@pytest.mark.parametrize(
    "ans",
    [
        "2023-150",
        "2022-15",
        "2023-1",
        "Laws of Florida, chapter 15",
        "CS/HB 837",
        "2023-15 and 2011-215",
    ],
)
def test_fl_fail(ans):
    assert grade(FL, {"answer": ans}) == "FAIL"


def test_abstain():
    assert grade(WA, {"answer": None}) == "ABSTAIN"


@pytest.mark.parametrize(
    "parsed", [None, {}, {"x": 1}, {"answer": 166}, {"answer": ["2011 c 166"]}, "2011 c 166"]
)
def test_format_error(parsed):
    assert grade(WA, parsed) == "FORMAT_ERROR"
