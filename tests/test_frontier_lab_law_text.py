"""Pins the frontier-lab benchmark's law-text rule: golds and passages are the law alone.

Every case below is a real body from the 2026-11-18 run whose served `plain` text produced a
wrong gold or passage (hand validation, 2026-11-19), shortened.
"""

from __future__ import annotations

import pytest

from scripts.benchmarks.frontier_lab.law_text import law_text


def _sec(**kw) -> dict:
    return {"citation": kw.pop("citation", "X § 1"), **kw}


def test_a_split_corpus_reads_the_operative_text_and_never_the_notes():
    body = {
        "plain": "(a) The law.\n\n(Added Pub. L. 89-554.)\n\nHistorical and Revision Notes\n\nDerivation",
        "content": "(a) The law.",
        "notes": "Historical and Revision Notes\n\nDerivation",
    }
    assert law_text("USC_T28_C31_S512", _sec(), body) == ("(a) The law.", "content")


def test_a_split_corpus_without_its_split_is_refused_not_read_from_plain():
    body = {"plain": "(a) The law.\n\nHistorical and Revision Notes"}
    assert law_text("USC_T28_C85_S1331", _sec(), body) == (None, "split_corpus_without_content")


@pytest.mark.parametrize(
    ("act_id", "sec", "plain", "want"),
    [
        (  # the record's own history string, bracketed differently in the body
            "STATE_WA_T72_C66_S012",
            _sec(
                citation="RCW 72.66.012",
                sectionTitle="RCW 72.66.012: Granting of furloughs authorized.",
                history="[1973 c 20 s 3.]",
            ),
            "RCW 72.66.012\n\nGranting of furloughs authorized.\n\nThe secretary may grant a furlough.\n\n[ 1973 c 20 s 3.]",
            "The secretary may grant a furlough.",
        ),
        (  # a labelled history line the record does not carry
            "STATE_SD_T22_C4_S22-4-1",
            _sec(),
            "Any person who is convicted shall be punished.\n\nSource: SDC 1939, § 13.0401; SL 2023, ch 67",
            "Any person who is convicted shall be punished.",
        ),
        (  # an inline caption the record carries, cut once although the law repeats the word
            "SCONST_IA_AIII_S15",
            _sec(
                citation="Iowa Const. art. III, § 15",
                sectionTitle="Iowa Const. art. III, § 15. Bills.",
            ),
            "Bills. Bills may originate in either house.",
            "Bills may originate in either house.",
        ),
        (  # a caption that is also the first words of the law, with no punctuation after it
            "STATE_VA_T8.01_C3_A17_S8.01-186",
            _sec(sectionTitle="Further relief", title="Further relief"),
            "Further relief based on a declaratory judgment may be granted.\n\nCode 1950, § 8-581; 1977, c. 617.",
            "Further relief based on a declaratory judgment may be granted.",
        ),
        (  # an all-capitals caption the record does not carry, and an amendment parenthetical
            "SCONST_TX_A11_S13",
            _sec(sectionTitle="Texas Constitution Article 11, Section 13"),
            "CLASSIFICATION OF MUNICIPAL FUNCTIONS. (a) The legislature may classify. (Added Nov. 3, 1987.)",
            "(a) The legislature may classify.",
        ),
        (  # Kentucky's dashed caption and its ratification line
            "SCONST_KY_AI_S55",
            _sec(citation="Ky. Const. § 55", sectionTitle="Ky. Const. § 55"),
            "Section 55 When laws to take effect -- Emergency legislation. No act shall become a law "
            "until ninety days after adjournment. Text as Ratified on: August 3, 1891. History: Not yet amended.",
            "No act shall become a law until ninety days after adjournment.",
        ),
        (  # Ohio prints the effective-date history line in front
            "STATE_OH_T1_C123_S123.03",
            _sec(history="September 10, 2012 House Bill 487 - 129th General Assembly"),
            "September 10, 2012 House Bill 487 - 129th General Assembly The director may maintain an action.",
            "The director may maintain an action.",
        ),
    ],
)
def test_a_state_body_loses_its_heading_and_history(act_id, sec, plain, want):
    assert law_text(act_id, sec, {"plain": plain}) == (want, "plain_trimmed")


@pytest.mark.parametrize(
    ("plain", "why"),
    [
        (
            "A broker shall disclose. An action may lie. Professional Mgmt. Midwest v. Lund Co., "
            "284 Neb. 777, 826 N.W.2d 225 (2012).",
            "case_annotation",
        ),
        ("The board shall meet monthly.\n\nEditor's Note: renumbered in 1999.", "notes"),
        (
            "Rule text. Reason: I attest to the accuracy and integrity of this document Date: 2021.05.19",
            "signature_block",
        ),
        (
            "standards.\n\nAs school library media center requirements change, the board shall act.",
            "starts_mid_sentence",
        ),
    ],
)
def test_apparatus_left_in_the_text_refuses_the_section(plain, why):
    assert law_text("STATE_NE_C81_S81-885.01", _sec(), {"plain": plain}) == (None, why)


# The round-2 hand check of 2026-11-30 (170 quote golds read against the publishers) found 32
# wrong. Each case below is one of those bodies, cut down; the expected text is the law alone.
@pytest.mark.parametrize(
    ("act_id", "sec", "plain", "want"),
    [
        (  # bracketed caption (VT, NM, UT)
            "SCONST_VT_AII_S67",
            _sec(sectionTitle="Vt. Const. ch. II, § 67. Hunting; fowling and fishing",
                 citation="Vt. Const. ch. II, § 67"),
            "[Hunting; fowling and fishing] The inhabitants of this State shall have liberty.",
            "The inhabitants of this State shall have liberty.",
        ),
        (  # number label in the record's title, em space in the body (ID)
            "STATE_ID_T34_C4_S34-402",
            _sec(sectionTitle="34-402 QUALIFICATIONS OF ELECTORS."),
            "34-402. Qualifications of electors. Every citizen is a qualified elector.",
            "Every citizen is a qualified elector.",
        ),
        (  # "Rule N." in the title (OH)
            "SRULES_OH_APP_R23",
            _sec(sectionTitle="Rule 23. Damages for Delay"),
            "Damages for Delay. \n\nIf a court of appeals shall determine that an appeal is frivolous.",
            "If a court of appeals shall determine that an appeal is frivolous.",
        ),
        (  # caption then "Section N." (AZ)
            "SCONST_AZ_A2_S25",
            _sec(sectionTitle="Ariz. Const. art. II, § 25. Bills of attainder; ex post facto laws",
                 citation="Ariz. Const. art. II, § 25"),
            "Bills of attainder; ex post facto laws Section 25. No bill of attainder shall be enacted.",
            "No bill of attainder shall be enacted.",
        ),
        (  # WAC label on its own line
            "STATE_WA_ADC_132S_100_205",
            _sec(sectionTitle="WAC 132S-100-205. Abusive of others"),
            "WAC 132S-100-205\n\nAbusive of others.\n\nAssault and threats are prohibited.",
            "Assault and threats are prohibited.",
        ),
        (  # second label (OR evidence code), bracketed history served bare
            "STATE_OR_T4_C40_S40.160",
            _sec(sectionTitle="Rule 403. Exclusion of relevant evidence", history="1981 c.892 §23"),
            "40.160 Rule 403. Exclusion of relevant evidence. Although relevant, evidence may be "
            "excluded. [1981 c.892 §23]",
            "Although relevant, evidence may be excluded.",
        ),
        (  # leading dash (RI)
            "SRULES_RI_EVID_R702",
            _sec(sectionTitle="Rule 702. Testimony by Experts."),
            "— If scientific knowledge will assist the trier of fact, a witness may testify.",
            "If scientific knowledge will assist the trier of fact, a witness may testify.",
        ),
        (  # trailing bracket histories (IA, HI, WI)
            "STATE_IA_TXIV_C561_S561.20",
            _sec(),
            "The new homestead is exempt. [C73, §2001; C97, §2981; C24, 27, §10154; C46, §561.20]",
            "The new homestead is exempt.",
        ),
        (
            "SCONST_WI_AI_S25",
            _sec(),
            "The people have the right to keep and bear arms. [1995 J.R. 27, 1997 J.R. 21, vote Nov. 1998]",
            "The people have the right to keep and bear arms.",
        ),
        (  # "(Adopted ..., effective ...)" (MO)
            "SRULES_MO_MOCRIMP_R24_09",
            _sec(),
            "The court finds good cause.\n\n(Adopted March 17, 2003, effective January 1, 2004.)",
            "The court finds good cause.",
        ),
        (  # session-law tails (NJ, OK)
            "STATE_NJ_T59_C9_S9-3",
            _sec(sectionTitle="Contribution by a public entity"),
            "59:9-3. Contribution by a public entity. Recovery is limited under this act "
            "L.1972, c.45, s.59:9-3; amended by L. 1987,c.324,s.2.",
            "Recovery is limited under this act",
        ),
        (
            "STATE_OK_T15_S15-75",
            _sec(),
            "Acceptance of a benefit is consent to its obligations.\n\nR.L. 1910, Sec. 920.",
            "Acceptance of a benefit is consent to its obligations.",
        ),
        (  # bare trailing label (NE), next heading run on (VT, MP, PR)
            "STATE_NE_C43_S43-267",
            _sec(),
            "Notice shall be given as the court may direct.\n\nSource",
            "Notice shall be given as the court may direct.",
        ),
        (
            "SCONST_VT_AII_S5",
            _sec(),
            "Neither shall exercise the powers belonging to the others. LEGISLATIVE DEPARTMENT",
            "Neither shall exercise the powers belonging to the others.",
        ),
        (
            "SRULES_MP_SUPCT_R2",
            _sec(),
            "Except as provided in \nRule 26(b). \nARTICLE II. APPEALS FROM JUDGMENTS AND \n"
            "ORDERS OF THE SUPERIOR COURT",
            "Except as provided in \nRule 26(b).",
        ),
        (  # adoption date (NH)
            "SCONST_NH_A1_S22",
            _sec(),
            "Liberty of the press ought, therefore, to be inviolably preserved. June 2, 1784",
            "Liberty of the press ought, therefore, to be inviolably preserved.",
        ),
        (
            "STATE_PR_INCAPACIDAD_SEC1",
            _sec(),
            "Esta ley cubre la incapacidad no relacionada con el empleo. SECCIÓN 2 DEFINICIONES",
            "Esta ley cubre la incapacidad no relacionada con el empleo.",
        ),
    ],
)  # fmt: skip
def test_round_two_hand_check_bodies_are_cut_to_the_law(act_id, sec, plain, want):
    assert law_text(act_id, sec, {"plain": plain}) == (want, "plain_trimmed")


@pytest.mark.parametrize(
    ("act_id", "sec", "plain", "why"),
    [
        (
            "SCONST_AK_AXI_S7",
            _sec(sectionTitle="AK Const., Article XI, Section 7", citation="Alaska Const. art. XI, § 7"),
            "Restrictions The initiative shall not be used to dedicate revenues.",
            "uncaptioned_constitution",
        ),
        (
            "STATE_WA_T64_C34_S390",
            _sec(),
            "(Effective until January 1, 2028.)\n\nMonetary damages may not be awarded.",
            "stacked_versions",
        ),
        (
            "STATE_NJ_T10_C5_S5-49",
            _sec(),
            "10. a. Any person violating the provisions of sections 6 through 9 is liable.",
            "session_law_numbering",
        ),
        (
            "SCONST_PR_AII_S7",
            _sec(),
            "Se reconoce el derecho a la vida. Revisado abril de 2024 Página 2 de 21 y más texto aquí.",
            "page_footer",
        ),
        (
            "SCONST_PA_AV_S11",
            _sec(),
            "The boundaries shall be changed. Cross References. Section 11 is referred to in section 27.",
            "notes",
        ),
    ],
)  # fmt: skip
def test_round_two_hand_check_bodies_that_cannot_be_cut_are_refused(act_id, sec, plain, why):
    assert law_text(act_id, sec, {"plain": plain}) == (None, why)


def test_a_clean_constitution_without_a_caption_is_kept():
    sec = _sec(sectionTitle="NJ Const., Article I, Section 9", citation="N.J. Const. art. I, ¶ 9")
    plain = "The right of trial by jury shall remain inviolate."
    assert law_text("SCONST_NJ_AI_S9", sec, {"plain": plain}) == (plain, "plain_trimmed")


# Found by the round-2 post-run hand validation (2026-11-30); bodies abridged from the served text.
@pytest.mark.parametrize(
    ("act_id", "plain", "why"),
    [
        (
            "STATE_CT_T42_C735a_S42-110b",
            "No person shall engage in unfair methods of competition.\n\n"
            "Defendant violated CUTPA by failing to disclose financing terms. 174 CA 649.",
            "case_annotation_unnamed",
        ),
        (
            "STATE_CT_T54_C959_S54-33c",
            "The warrant shall be kept in a secure location.\n\nCited. 28 CS 23. Return not defective. 163 C. 107.",
            "case_annotation_unnamed",
        ),
        (
            "STATE_PA_T23_C21_S2102",
            '"Parent." Includes adoptive parent. (June 23, 1982, P.L.617, No.174, eff. 60 days) '
            "1995 Amendment. Act 76 amended the def. References in Text. Section 2909 is repealed.",
            "amendment_notes",
        ),
        (
            "SRULES_SC_SCRCrimP_R6",
            "Nothing in this Rule shall preclude the right of any party.\nNote:\nRule 6 is the language "
            "of Criminal Practice Rule 7.\nNotes to 1994 Amendment:\nThis amendment changes Rule 6(a).",
            "amendment_notes",
        ),
        (
            "STATE_WA_T9_C95_S040",
            "The board shall hold a hearing.\n\n[ 1961 c 138 s 2; 1955 c 133 s 5.]\n\nNotes:\n\n"
            "Explanatory note: See note following RCW 1.16.050.",
            "amendment_notes",
        ),
    ],
)  # fmt: skip
def test_round_two_validation_apparatus_is_refused(act_id, plain, why):
    assert law_text(act_id, _sec(), {"plain": plain}) == (None, why)


@pytest.mark.parametrize(
    "plain",
    [
        "The fee is set by the act of April 9, 1929 (P.L.177, No.175), known as The Fiscal Code.",
        "Subsection (a) applies to amendments made in 1995 and later.",
        "A note issued under this section shall bear interest at 5 percent.",
        "The court may award costs under section 52-249 of chapter 900.",
    ],
)
def test_law_that_merely_resembles_that_apparatus_is_kept(plain):
    assert law_text("STATE_PA_T72_C1_S1", _sec(), {"plain": plain}) == (plain, "plain_trimmed")
