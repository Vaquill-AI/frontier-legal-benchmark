"""History check for the frontier-lab benchmark's fabricated citations. No network."""

import json

import pytest

from scripts.benchmarks.frontier_lab import history_check as hc
from scripts.benchmarks.frontier_lab import make_items as mi

FL_NAMES = ["Florida Statutes", "Fla. Stat."]


def test_number_alone_in_a_neighbour_is_not_a_match():
    assert hc.number_in("see section 810.04, Fla. Stat.", "810.04")
    assert hc.number_in("(810.04); entering", "810.04")
    assert hc.number_in("under 810.04.", "810.04")
    assert not hc.number_in("section 810.041 provides", "810.04")
    assert not hc.number_in("section 1810.04 provides", "810.04")
    assert not hc.number_in("section 810.04-1 provides", "810.04")
    assert not hc.number_in("section 810.0401", "810.04")


def test_snippet_with_number_and_code_name_is_strong():
    text = "burglary under section 810.04, Florida Statutes (1979)"
    assert hc.classify_passage(text, "810.04", FL_NAMES, opinion_has_name=False) == "strong"


def test_number_without_code_name_needs_the_opinion_level_guarantee():
    text = "breaking and entering a railroad car (810.04); misdemeanor (810.05)"
    assert hc.classify_passage(text, "810.04", FL_NAMES, opinion_has_name=False) is None
    assert hc.classify_passage(text, "810.04", FL_NAMES, opinion_has_name=True) == "opinion"


def test_neighbouring_number_is_not_evidence_even_with_the_code_name():
    text = "section 810.041, Florida Statutes"
    assert hc.classify_passage(text, "810.04", FL_NAMES, opinion_has_name=True) is None


def test_case_evidence_carries_the_case_and_prefers_strong():
    results = [
        {
            "case": {"caseName": "A v. B", "citations": ["1 So. 2d 1"]},
            "passages": [{"text": "listed (810.04) here"}],
        },
        {
            "case": {"caseName": "State v. Hicks", "citations": ["421 So. 2d 510"]},
            "passages": [{"text": "s. 810.04, Fla. Stat. (1979)"}],
        },
    ]
    ev = hc.case_evidence(results, "810.04", FL_NAMES, name_in_query=True)
    assert ev["strength"] == "strong"
    assert ev["case"] == "State v. Hicks"
    assert hc.case_evidence([], "810.04", FL_NAMES, name_in_query=True) is None


def test_session_law_hit_needs_the_number_as_a_token():
    hit = {
        "sessionLawId": "us1_x",
        "passage": {"snippet": "amends section 810.04 of the Florida Statutes"},
        "amendedSections": [],
    }
    assert hc.session_evidence([hit], "810.04", FL_NAMES)["session_law_id"] == "us1_x"
    near = {**hit, "passage": {"snippet": "amends section 810.041 of the Florida Statutes"}}
    assert hc.session_evidence([near], "810.04", FL_NAMES) is None
    listed = {"sessionLawId": "us1_y", "passage": None, "amendedSections": ["810.04"]}
    assert hc.session_evidence([listed], "810.04", FL_NAMES) is not None


def test_parse_citation():
    spec = hc.parse_citation("Fla. Stat. § 810.04")
    assert spec["number"] == "810.04" and spec["state"] == "fl"
    assert hc.parse_citation("Ohio Rev. Code § 2301.19")["state"] == "oh"
    assert hc.parse_citation("Fed. R. Evid. 597") is None


@pytest.fixture
def history_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(mi, "HISTORY_RAW", tmp_path)
    return tmp_path


def test_make_items_refuses_existed_and_unchecked(history_dir):
    cite = "Fla. Stat. § 810.04"
    assert mi.history_refusal(cite) == "history_unchecked"
    (history_dir / f"{mi.fab_key(cite)}.json").write_text(json.dumps({"verdict": "existed"}))
    assert mi.history_refusal(cite) == "history_existed"
    (history_dir / f"{mi.fab_key(cite)}.json").write_text(json.dumps({"verdict": "possible"}))
    assert mi.history_refusal(cite) == "history_possible"
    (history_dir / f"{mi.fab_key(cite)}.json").write_text(
        json.dumps({"verdict": "no_history_found"})
    )
    assert mi.history_refusal(cite) is None
    (history_dir / f"{mi.fab_key(cite)}.json").write_text(json.dumps({"verdict": "unsupported"}))
    assert mi.history_refusal(cite) is None


def test_history_key_matches_the_candidate_key():
    assert hc.parse_citation("Mo. Rev. Stat. § 542.401")["number"] == "542.401"
    assert mi.fab_key("Mo. Rev. Stat. § 542.401") == "d93c6e9cfe8f305e"


@pytest.mark.parametrize(
    ("cite", "text"),
    [
        # The three false matches of the 2026-11-30 run, all on round-1 items (read against the publisher).
        ("11 U.S.C. § 336", "4) Claims 336, 339, 349 under 35 U.S.C. § 103(a) as obvious"),
        (
            "42 U.S.C. § 12105",
            "Fin. Code, § 12105, added by Stats. 2002 ... (33 U.S.C. § 1251 et seq.)",
        ),
        ("20 C.F.R. § 416.936", "under 42 C.F.R. § 416.936 the agency"),
    ],
)
def test_a_federal_number_counts_only_with_its_own_title(cite, text):
    spec = hc.parse_citation(cite)
    assert hc.classify_passage(text, spec["number"], spec["names"], opinion_has_name=False) is None


def test_a_federal_citation_printed_as_one_is_strong():
    spec = hc.parse_citation("20 C.F.R. § 416.936")
    text = "consider 20 C.F.R. § 416.936 (1983), which provides that"
    assert (
        hc.classify_passage(text, spec["number"], spec["names"], opinion_has_name=False) == "strong"
    )
