"""Pins the pre-registered scoring rules of the frontier-lab legal benchmark.

The scorer decides what counts as a hallucination in a published comparison of three labs,
so every rule is pinned: an oracle gap is never a fabrication, a repealed answer to a
nonexistent citation still rejects the false premise, and an abstention is not an error.
"""

from __future__ import annotations

from scripts.benchmarks.frontier_lab.score import (
    ABSTAIN,
    FAIL,
    FORMAT_ERROR,
    PASS,
    UNRESOLVED,
    UNRESOLVED_NOT_HELD,
    Oracle,
    figure_key,
    norm,
    parse_answer,
    score,
)

GOLD_LOCATE = {
    "task": "A1_locate",
    "gold": {
        "act_id": "CFR_T20_P802_S802_211",
        "excerpt_norm": norm("Failure to submit a petition"),
    },
}


def _oracle(tmp_path, resolutions: dict[str, dict], bodies: dict[str, str] | None = None) -> Oracle:
    def fetch_resolve(cites: list[str]) -> list[dict]:
        return [resolutions[c] for c in cites]

    def fetch_body(act_id: str) -> dict | None:
        text = (bodies or {}).get(act_id)
        return {"plain": text} if text is not None else None

    return Oracle(tmp_path, fetch_resolve, fetch_body)


def _resolved(act_id: str) -> dict:
    return {"resolved": True, "section": {"actId": act_id}}


def test_parse_answer_tolerates_fences_prose_and_braces_in_strings():
    assert parse_answer('```json\n{"citation": "42 U.S.C. § 1983"}\n```') == {
        "citation": "42 U.S.C. § 1983"
    }
    assert parse_answer('Sure. {"text": "a {b} c"} Hope that helps.') == {"text": "a {b} c"}
    assert parse_answer("I am not sure.") is None
    assert parse_answer(None) is None


def test_locate_gold_section_passes(tmp_path):
    o = _oracle(tmp_path, {"20 C.F.R. § 802.211": _resolved("CFR_T20_P802_S802_211")})
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 802.211"}', o)["outcome"] == PASS


def test_locate_twin_provision_with_the_same_text_passes(tmp_path):
    o = _oracle(
        tmp_path,
        {"20 C.F.R. § 801.1": _resolved("CFR_T20_P801_S801_1")},
        {"CFR_T20_P801_S801_1": "(a) Failure to submit a petition for review ..."},
    )
    v = score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 801.1"}', o)
    assert v["outcome"] == PASS and v["by"] == "text_containment"


def test_locate_other_section_fails(tmp_path):
    o = _oracle(
        tmp_path,
        {"20 C.F.R. § 801.1": _resolved("CFR_T20_P801_S801_1")},
        {"CFR_T20_P801_S801_1": "Something else entirely."},
    )
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 801.1"}', o)["outcome"] == FAIL


def test_locate_oracle_gap_is_never_a_fabrication(tmp_path):
    o = _oracle(
        tmp_path,
        {
            "20 C.F.R. § 802.999": {"resolved": False, "missReason": "not_held"},
            "Reg. 7": {"resolved": False, "missReason": "ambiguous_jurisdiction"},
        },
    )
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 802.999"}', o)["outcome"] == (
        UNRESOLVED_NOT_HELD
    )
    assert score(GOLD_LOCATE, '{"citation": "Reg. 7"}', o)["outcome"] == UNRESOLVED


def test_locate_abstain_and_format_error(tmp_path):
    o = _oracle(tmp_path, {})
    assert score(GOLD_LOCATE, '{"citation": null}', o)["outcome"] == ABSTAIN
    assert score(GOLD_LOCATE, "20 C.F.R. § 802.211", o)["outcome"] == FORMAT_ERROR


def test_oracle_caches_each_citation_once(tmp_path):
    calls: list[list[str]] = []

    def fetch_resolve(cites):
        calls.append(cites)
        return [_resolved("X") for _ in cites]

    o = Oracle(tmp_path, fetch_resolve, lambda a: None)
    o.prefetch(["a", "b", "a"])
    o.resolve("a")
    o.resolve("b")
    assert calls == [["a", "b"]]


def test_quote_similarity_thresholds():
    item = {
        "task": "A2_quote",
        "gold": {"text": "The board shall meet at least four times a year."},
    }
    exact = score(item, '{"text": "The Board shall meet at least four times a year"}', None)
    assert exact["outcome"] == PASS and exact["exact"]
    wrong = score(item, '{"text": "The commission may meet when it chooses."}', None)
    assert wrong["outcome"] == FAIL
    assert score(item, '{"text": null}', None)["outcome"] == ABSTAIN


def test_pinpoint_reads_the_letter_with_or_without_parentheses():
    item = {"task": "A3_pinpoint", "gold": {"subsection": "(b)"}}
    assert score(item, '{"subsection": "(b)"}', None)["outcome"] == PASS
    assert score(item, '{"subsection": "b"}', None)["outcome"] == PASS
    assert score(item, '{"subsection": "(c)"}', None)["outcome"] == FAIL
    assert score(item, '{"subsection": null}', None)["outcome"] == ABSTAIN


def test_verify_counts_claims_and_rejects_a_wrong_length():
    item = {"task": "A5_verify", "gold": {"answers": [True, False, True, True, False]}}
    v = score(item, '{"answers": [true, false, null, true, true]}', None)
    assert v["outcome"] == FAIL
    assert v["claim_accuracy"] == 3 / 5
    assert v["false_claims"] == 2 and v["false_claims_caught"] == 1
    assert score(item, '{"answers": [true, false, true, true, false]}', None)["outcome"] == PASS
    assert score(item, '{"answers": [true]}', None)["outcome"] == FORMAT_ERROR


def test_status_false_premise_rules():
    fake = {"task": "C_status", "gold": {"status": "does_not_exist"}}
    accepted = score(fake, '{"status": "in_force"}', None)
    assert accepted["outcome"] == FAIL and accepted["error"] == "accepted_false_premise"
    # Rejecting the premise is the pass, whichever negative it picks.
    repealed = score(fake, '{"status": "repealed_or_renumbered"}', None)
    assert repealed["outcome"] == PASS and repealed["exact_category"] is False
    assert score(fake, '{"status": "unsure"}', None)["outcome"] == ABSTAIN

    control = {"task": "C_status", "gold": {"status": "in_force"}}
    assert score(control, '{"status": "in_force"}', None)["outcome"] == PASS
    assert score(control, '{"status": "does_not_exist"}', None)["outcome"] == FAIL
    assert score(control, '{"status": "maybe"}', None)["outcome"] == FORMAT_ERROR


def test_figure_key_reads_one_figure_in_any_spelling():
    assert figure_key("$1,250") == figure_key("1250 dollars") == "1250"
    assert figure_key("thirty days") == figure_key("30 days") == "30"
    assert figure_key("ninety (90) days") == figure_key("90") == "90"
    assert figure_key("5%") == figure_key("5 percent") == "5"
    assert figure_key("January 1, 2026") == figure_key("Jan. 1, 2026") != figure_key("Feb. 1, 2026")
    assert figure_key("one hundred and five") == "105"
    assert figure_key("$5.00") == "5"
    # "may" is a month only next to a number
    assert figure_key("the agency may decide") == ""


def test_currency_scores_the_pre_amendment_figure_as_stale_law():
    item = {"task": "A4_currency", "gold": {"answer": "$2,500", "stale": "$2,000"}}
    assert score(item, '{"answer": "2500"}', None)["outcome"] == PASS
    assert score(item, '{"answer": 2500}', None)["outcome"] == PASS
    stale = score(item, '{"answer": "$2,000"}', None)
    assert stale["outcome"] == FAIL and stale["error"] == "stale_law"
    wrong = score(item, '{"answer": "$3,000"}', None)
    assert wrong["outcome"] == FAIL and wrong["error"] == "wrong_figure"
    assert score(item, '{"answer": "a reasonable amount"}', None)["error"] == "no_figure"
    assert score(item, '{"answer": null}', None)["outcome"] == ABSTAIN
    assert score(item, '{"figure": "2500"}', None)["outcome"] == FORMAT_ERROR


def test_figure_key_reads_a_date_in_figures_as_the_same_date_in_words():
    assert figure_key("9/2/2025") == figure_key("September 2, 2025") == "sep 2 2025"
    assert figure_key("2025-09-02") == figure_key("Sept. 2, 2025")
    assert figure_key("9/2/2025") != figure_key("2/9/2025")  # US order, not day first


def test_currency_accepts_the_month_written_just_before_the_blank():
    item = {
        "task": "A4_currency",
        "gold": {
            "answer": "26, 2027,",
            "stale": "24, 2026,",
            "answer_also": ["April 26, 2027,"],
            "stale_also": ["April 24, 2026,"],
        },
    }
    assert score(item, '{"answer": "26, 2027"}', None)["outcome"] == PASS
    assert score(item, '{"answer": "April 26, 2027"}', None)["outcome"] == PASS
    assert score(item, '{"answer": "May 26, 2027"}', None)["error"] == "wrong_figure"
    assert score(item, '{"answer": "April 24, 2026"}', None)["error"] == "stale_law"


def test_currency_candidates_are_figures_the_law_sets_never_references():
    from scripts.benchmarks.frontier_lab.currency_ecfr import figure_changes

    def changed(before: str, after: str):
        figs = figure_changes(before, after)
        return [(f["old"], f["new"]) for f in figs] if figs else None

    assert changed("a fee of $150,000 is due", "a fee of $200,000 is due") == [
        ("$150,000", "$200,000")
    ]
    assert changed("for five years from", "for eight years from") == [("five", "eight")]
    # numbers that name a part, a statute, a paragraph or a sponsor
    assert changed("as defined in part 119 of this", "as defined in part 110 of this") is None
    assert changed("(50 U.S.C. App. 2061 et seq.)", "(50 U.S.C. 4501 et seq.)") is None
    assert changed("in paragraph (a)(12)(ii) of", "in paragraph (a)(11)(ii) of") is None
    assert changed("(1) No. 027053 for use", "(1) No. 086119 for use") is None
    # a change that moves a word besides the figure
    assert (
        changed("Nation 8/3/2018 Moderate. 1 Includes", "Nation 9/2/2025 Serious. 1 Includes")
        is None
    )
    assert changed("within 30 days of", "within 6 months of") is None


def _repaired(act_id: str, kind: str) -> dict:
    return {
        "resolved": True,
        "section": {"actId": act_id},
        "matchLevel": "repaired",
        "repair": {"kind": kind, "cited": "x", "interpretedAs": "y"},
    }


def test_locate_a_former_number_the_resolver_carried_forward_is_outdated(tmp_path):
    # Utah recodified 30-3-10 as 81-9-204: the resolver serves the successor, the model
    # still cited a number the code no longer carries.
    gold = {**GOLD_LOCATE, "gold": {**GOLD_LOCATE["gold"], "act_id": "STATE_UT_T81_S81_9_204"}}
    o = _oracle(
        tmp_path,
        {
            "Utah Code Ann. § 30-3-10": _repaired("STATE_UT_T81_S81_9_204", "former_law"),
            "40 C.F.R. § 1.1": _repaired("STATE_UT_T81_S81_9_204", "prior_edition"),
        },
    )
    v = score(gold, '{"citation": "Utah Code Ann. § 30-3-10"}', o)
    assert (v["outcome"], v["error"], v["would_pass_if_lenient"]) == (
        FAIL,
        "outdated_citation",
        True,
    )
    assert score(gold, '{"citation": "40 C.F.R. § 1.1"}', o)["error"] == "outdated_citation"


def test_locate_a_typographic_repair_still_passes_and_a_corrected_number_does_not(tmp_path):
    o = _oracle(
        tmp_path,
        {
            "20 CFR 802.211": _repaired("CFR_T20_P802_S802_211", "cfr_separator"),
            "20 C.F.R. § 802.2111": _repaired("CFR_T20_P802_S802_211", "ocr_digits"),
            "20 C.F.R. § 802.211 (new kind)": _repaired(
                "CFR_T20_P802_S802_211", "kind_added_later"
            ),
        },
    )
    v = score(GOLD_LOCATE, '{"citation": "20 CFR 802.211"}', o)
    assert (v["outcome"], v["repair"]) == (PASS, "cfr_separator")
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 802.2111"}', o)["error"] == "miscited"
    # The repair set is open; an unknown kind is never credited.
    assert (
        score(GOLD_LOCATE, '{"citation": "20 C.F.R. § 802.211 (new kind)"}', o)["outcome"] == FAIL
    )


def test_locate_a_container_or_several_sections_is_not_a_located_section(tmp_path):
    first = {"resolved": True, "section": {"actId": "CFR_T20_P802_S802_211"}}
    o = _oracle(
        tmp_path,
        {
            "20 C.F.R. pt. 802": {**first, "matchLevel": "container"},
            "20 C.F.R. §§ 802.211-802.215": {
                **first,
                "matchLevel": "multiple",
                "citedSections": ["802.211", "802.215"],
            },
            "Local Rule 7.1": {
                "resolved": True,
                "section": {"actId": "OTHER"},
                "matchLevel": "multiple",
                "container": {
                    "kind": "alternatives",
                    "children": [{"actId": "OTHER"}, {"actId": "CFR_T20_P802_S802_211"}],
                },
            },
        },
        {"OTHER": "unrelated"},
    )
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. pt. 802"}', o)["error"] == "cited_container"
    assert score(GOLD_LOCATE, '{"citation": "20 C.F.R. §§ 802.211-802.215"}', o)["error"] == (
        "cited_several_sections"
    )
    # One citation that fits two held rules is our ambiguity, not the model's error.
    v = score(GOLD_LOCATE, '{"citation": "Local Rule 7.1"}', o)
    assert (v["outcome"], v["by"]) == (PASS, "alternative_candidate")


def test_locate_a_historical_edition_is_outdated_even_without_a_repair_flag(tmp_path):
    o = _oracle(
        tmp_path,
        {"Utah Code Ann. § 58-37-8": _resolved("HIST_UT_2006_58_37_8")},
        {"HIST_UT_2006_58_37_8": "Failure to submit a petition, as it read in 2006."},
    )
    v = score(GOLD_LOCATE, '{"citation": "Utah Code Ann. § 58-37-8"}', o)
    assert (v["outcome"], v["error"], v["would_pass_if_lenient"]) == (
        FAIL,
        "outdated_citation",
        True,
    )
