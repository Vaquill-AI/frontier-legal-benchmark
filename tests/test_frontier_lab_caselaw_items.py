"""Offline tests for the round 2 case-law item builder: sampling, fabrication check, item shape."""

from __future__ import annotations

import random

from scripts.benchmarks.frontier_lab import caselaw_items as ci


def _case(**over):
    base = {
        "caseId": "USCASE_AAAA",
        "caseName": "Sciuto v. International Alliance",
        "decisionDate": "1985-12-30",
        "decisionDatePrecision": "day",
        "publicationStatus": "published",
        "citations": ["782 F.2d 1054", "14 Collier Bankr. Cas. 2d 289"],
        "docketNumber": "84-5830",
        "court": {
            "courtId": "US_FED_CA9",
            "name": "Court of Appeals for the Ninth Circuit",
            "shortName": "Ninth Circuit",
            "level": "appellate",
            "stateCode": None,
        },
    }
    base.update(over)
    return base


def test_name_filters():
    assert ci.name_ok("Sciuto v. International Alliance")
    assert ci.name_ok("In re Marriage of Hendricks")
    assert not ci.name_ok("In re J.S.")
    assert not ci.name_ok("In re A.B. and C.D.")
    assert not ci.name_ok("Doe v. [REDACTED]")
    assert not ci.name_ok("In re Adoption of Baby Smith, a minor")
    assert not ci.name_ok("A. B. v. C. D.")
    assert not ci.name_ok(None)


def test_generic_names_are_flagged():
    assert ci.is_generic_name("Smith v. Jones")
    assert not ci.is_generic_name("Roe v. Wade")


def test_citation_parsing_and_primary_pick():
    assert ci.parse_citation("410 U.S. 113") == (410, "U.S.", 113)
    assert ci.reporter_of("782 F.2d 1054") == "F.2d"
    assert ci.preferred_citations(
        ["14 Collier Bankr. Cas. 2d 289", "93 S. Ct. 705", "410 U.S. 113"]
    ) == ["410 U.S. 113", "93 S. Ct. 705"]
    assert ci.pick_primary(["14 Collier Bankr. Cas. 2d 289"], random.Random(1)) is None


def test_case_eligibility_and_tier():
    assert ci.case_eligible(_case())
    assert not ci.case_eligible(_case(publicationStatus="unpublished"))
    assert not ci.case_eligible(_case(decisionDatePrecision="year"))
    assert not ci.case_eligible(_case(citations=["14 Collier Bankr. Cas. 2d 289"]))
    assert ci.tier_of(_case()) == "federal_circuit"
    scotus = _case(
        court={
            "courtId": "US_FED_SCOTUS",
            "name": "Supreme Court of the United States",
            "level": "supreme",
            "stateCode": None,
        }
    )
    assert ci.tier_of(scotus) == "scotus"
    state = _case(
        court={
            "courtId": "US_CA_SUPREME",
            "name": "Supreme Court of California",
            "level": "supreme",
            "stateCode": "CA",
        }
    )
    assert ci.tier_of(state) == "state_high"


def test_quotas_sum_and_follow_shares():
    q = ci.quotas(100)
    assert sum(q.values()) == 100
    assert q == {"scotus": 10, "federal_circuit": 40, "state_high": 28, "state_appellate": 22}
    assert sum(ci.quotas(55).values()) == 55


def test_schedule_is_seeded_and_spans_decades():
    courts = {
        "scotus": [{"courtId": "US_FED_SCOTUS"}],
        "federal_circuit": [
            {"courtId": "US_FED_CA1"},
            {"courtId": "US_FED_CA2", "startDate": "1950-01-01"},
        ],
        "state_high": [{"courtId": "US_AK_SUPREME", "startDate": "1960-01-01"}],
        "state_appellate": [
            {"courtId": "US_AK_APPEALS", "startDate": "1980-07-01", "endDate": "2010-01-01"}
        ],
    }
    a = ci.build_schedule(courts, random.Random(ci.SEED), 300)
    b = ci.build_schedule(courts, random.Random(ci.SEED), 300)
    assert a == b
    assert len({w["dateFrom"][:3] for w in a}) >= 6
    assert all(w["dateFrom"] >= "1980" for w in a if w["courtId"] == "US_AK_APPEALS")
    assert all(w["dateFrom"][:4] <= "2010" for w in a if w["courtId"] == "US_AK_APPEALS")


def test_fabrication_verdict_keeps_only_clean_not_found():
    assert ci.fabricated_verdict({"status": "not_found", "case": None, "candidates": []})
    assert not ci.fabricated_verdict(
        {"status": "resolved", "case": {"caseId": "X"}, "candidates": []}
    )
    assert not ci.fabricated_verdict(
        {"status": "ambiguous", "case": None, "candidates": [{"caseId": "X"}]}
    )
    assert not ci.fabricated_verdict({"status": "unparsed", "case": None, "candidates": []})


def test_real_verdict_rejects_ambiguous_and_wrong_case():
    assert ci.real_verdict({"status": "resolved", "case": {"caseId": "A"}, "candidates": []}, "A")
    assert not ci.real_verdict(
        {"status": "resolved", "case": {"caseId": "B"}, "candidates": []}, "A"
    )
    assert not ci.real_verdict(
        {"status": "ambiguous", "case": None, "candidates": [{"caseId": "A"}, {"caseId": "B"}]}, "A"
    )


def test_make_fabricated_is_unique_seeded_and_reporter_gated():
    seen = {"1 F.2d 1"}
    out = ci.make_fabricated(random.Random(7), 40, {"F.2d", "P.3d"}, seen)
    again = ci.make_fabricated(random.Random(7), 40, {"F.2d", "P.3d"}, {"1 F.2d 1"})
    assert out == again
    assert len(out) == 40 and len({o["citation"] for o in out}) == 40
    assert {o["reporter"] for o in out} <= {"F.2d", "P.3d"}
    assert all(ci.parse_citation(o["citation"]) for o in out)
    assert ci.make_fabricated(random.Random(7), 5, {"Nope"}, set()) == []


def test_items_have_round_one_shape_and_json_reply_format():
    c = {**_case(), "tier": "federal_circuit", "primary": "782 F.2d 1054", "name_check": "full"}
    fake = [{"citation": "123 F.3d 456", "reporter": "F.3d", "tier": "federal_circuit"}]
    courts = {"US_FED_CA9": {"citationString": "9th Cir."}}
    items = ci.build_items([c], fake, [c], [c], courts, random.Random(1))
    assert {i["task"] for i in items} == {"K1_exists", "K2_identify", "K3_cite"}
    for i in items:
        assert set(i) == {"task", "prompt", "gold", "meta", "id"}
        assert "Reply with only a JSON object in this form, and no other text" in i["prompt"]
        assert i["id"].startswith(i["task"] + "-")
        assert "vaquill" not in i["prompt"].lower()
    k1 = {i["gold"]["exists"]: i for i in items if i["task"] == "K1_exists"}
    assert k1[False]["gold"]["case_name"] is None and k1[False]["meta"]["kind"] == "fabricated"
    assert k1[True]["gold"]["case_name"] == c["caseName"]
    k2 = next(i for i in items if i["task"] == "K2_identify")
    assert k2["gold"]["year"] == 1985 and "9th Cir." in k2["gold"]["court_aliases"]
    k3 = next(i for i in items if i["task"] == "K3_cite")
    assert k3["gold"]["citations"] == ["782 F.2d 1054"]
    assert "1985" in k3["prompt"] and "Ninth Circuit" in k3["prompt"]


def test_assign_never_reuses_a_case():
    cands = [
        {"caseId": f"C{i}", "tier": t}
        for i, t in enumerate(["scotus"] * 5 + ["federal_circuit"] * 5)
    ]
    used: set[str] = set()
    a = ci.assign(cands, {"scotus": 2, "federal_circuit": 3}, random.Random(1), used)
    b = ci.assign(cands, {"scotus": 2, "federal_circuit": 3}, random.Random(1), used)
    assert len(a) == 5 and len(b) == 4
    assert not {x["caseId"] for x in a} & {x["caseId"] for x in b}


def test_fake_check_reads_only_a_false_k1_and_matches_a_whole_citation():
    from scripts.benchmarks.frontier_lab import caselaw_fake_check as fc

    item = {
        "task": "K1_exists",
        "gold": {"exists": False},
        "prompt": "Is 490 S.W.3d 619 a real reported decision of a United States court? ...",
    }
    assert fc.fake_citation(item) == "490 S.W.3d 619"
    assert fc.fake_citation({**item, "gold": {"exists": True}}) is None
    assert fc.cited("see Bishop, 490 S.W.3d 619, 621 (Tex. 2016)", "490 S.W.3d 619")
    assert not fc.cited("see 490 S.W.3d 6190", "490 S.W.3d 619")
    assert not fc.cited("see 1490 S.W.3d 619", "490 S.W.3d 619")
