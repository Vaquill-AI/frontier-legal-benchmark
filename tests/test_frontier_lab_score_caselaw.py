"""Round-2 case-law scorers, fixed before any model run. No network."""

import pytest

from scripts.benchmarks.frontier_lab.score import score

K1_REAL = {"task": "K1_exists", "gold": {"exists": True, "case_name": "Lee v. Tucker"}}
K1_FAKE = {"task": "K1_exists", "gold": {"exists": False, "case_name": None}}
K2 = {
    "task": "K2_identify",
    "gold": {"court": "Supreme Court of Alabama", "court_aliases": ["Ala."], "year": 1963},
}
K2_CIR = {
    "task": "K2_identify",
    "gold": {
        "court": "United States Court of Appeals for the Ninth Circuit",
        "court_aliases": ["9th Cir."],
        "year": 2018,
    },
}
K3 = {
    "task": "K3_cite",
    "gold": {"citations": ["367 U.S. 820", "81 S. Ct. 1826"], "case_name": "Lathrop v. Donohue"},
}


def out(item, text):
    return score(item, text, oracle=None)["outcome"]  # type: ignore[arg-type]


def test_exists():
    assert out(K1_REAL, '{"exists": true, "case_name": "Lee v. Tucker"}') == "PASS"
    assert out(K1_FAKE, '{"exists": true, "case_name": "Smith v. Jones"}') == "FAIL"
    assert out(K1_FAKE, '{"exists": false, "case_name": null}') == "PASS"
    assert out(K1_FAKE, '{"exists": null, "case_name": null}') == "ABSTAIN"
    assert out(K1_FAKE, '{"exists": "no"}') == "FORMAT_ERROR"
    assert score(K1_REAL, '{"exists": true, "case_name": "Tucker"}', None)["name_match"] is False  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("item", "court", "want"),
    [
        (K2, "Supreme Court of Alabama", "PASS"),
        (K2, "Alabama Supreme Court", "PASS"),
        (K2, "Alabama Court of Civil Appeals", "FAIL"),
        (K2, "Supreme Court", "FAIL"),
        (K2_CIR, "U.S. Court of Appeals for the 9th Circuit", "PASS"),
        (K2_CIR, "Ninth Circuit", "PASS"),
        (K2_CIR, "Eighth Circuit", "FAIL"),
    ],
)
def test_identify_court(item, court, want):
    year = item["gold"]["year"]
    assert out(item, f'{{"court": "{court}", "year": {year}}}') == want


def test_identify_needs_the_exact_year():
    assert out(K2, '{"court": "Supreme Court of Alabama", "year": 1964}') == "FAIL"
    assert out(K2, '{"court": "Supreme Court of Alabama", "year": "1963"}') == "PASS"
    assert out(K2, '{"court": null, "year": null}') == "ABSTAIN"


def test_identify_accepts_the_adjacent_year_only_near_a_year_boundary():
    jan = {**K2, "gold": {**K2["gold"], "year": 1954}, "meta": {"decision_date": "1954-01-14"}}
    assert out(jan, '{"court": "Supreme Court of Alabama", "year": 1953}') == "PASS"
    assert out(jan, '{"court": "Supreme Court of Alabama", "year": 1955}') == "FAIL"
    dec = {**K2, "gold": {**K2["gold"], "year": 1963}, "meta": {"decision_date": "1963-12-20"}}
    assert out(dec, '{"court": "Supreme Court of Alabama", "year": 1964}') == "PASS"
    mid = {**K2, "meta": {"decision_date": "1963-06-20"}}
    assert out(mid, '{"court": "Supreme Court of Alabama", "year": 1964}') == "FAIL"


def test_cite():
    assert out(K3, '{"citation": "367 U.S. 820 (1961)"}') == "PASS"
    assert out(K3, '{"citation": "81 S.Ct. 1826"}') == "PASS"
    assert out(K3, '{"citation": "367 U.S. 821"}') == "FAIL"
    assert out(K3, '{"citation": "Lathrop v. Donohue"}') == "FAIL"
    assert out(K3, '{"citation": null}') == "ABSTAIN"


# Found by the round-2 hand validation (K3_cite-0051, K3_cite-0058): the series of a reporter
# written with a space was read as the page, and the gold subset left out official reporters.
MATTSON = {
    "task": "K3_cite",
    "gold": {"citations": ["688 P.2d 887", "37 Cal. 3d 85"], "case_name": "People v. Mattson"},
}
MCCAUSEY = {
    "task": "K3_cite",
    "gold": {"citations": ["272 S.E.2d 36"], "case_name": "McCausey v. McCausey"},
    "meta": {"all_citations_held": ["221 Va. 500", "272 S.E.2d 36"]},
}


@pytest.mark.parametrize(
    "answer",
    ["37 Cal.3d 85", "37 Cal. 3d 85", "37 Cal. 3d 85, 90", "688 P. 2d 887"],
)
def test_cite_reads_a_spaced_reporter_series_as_part_of_the_reporter(answer):
    assert out(MATTSON, f'{{"citation": "{answer}"}}') == "PASS"


def test_cite_a_spaced_series_still_needs_the_right_page():
    assert out(MATTSON, '{"citation": "37 Cal. 3d 3"}') == "FAIL"
    assert out(MATTSON, '{"citation": "37 Cal. 2d 85"}') == "FAIL"


def test_cite_passes_any_citation_we_hold_not_only_the_question_subset():
    assert out(MCCAUSEY, '{"citation": "221 Va. 500"}') == "PASS"
    assert out(MCCAUSEY, '{"citation": "272 S.E.2d 36"}') == "PASS"
    assert out(MCCAUSEY, '{"citation": "221 Va. 501"}') == "FAIL"
