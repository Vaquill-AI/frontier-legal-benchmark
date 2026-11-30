"""The text of the law alone, for building benchmark golds and passages.

Found by the hand validation of 2026-11-19: every gold of the first round came from the
served `plain` body, which is the WHOLE body by design. For a United States Code section that
is the operative text followed by the source credit and every note (Historical and Revision
Notes, statutory notes, Executive Orders printed as notes); for a state body it is often a
heading in front and a Source or History line behind, and for some publishers (Nebraska,
Hawaii) case annotations. 21 of 40 quote golds and 16 passages were wrong because of it.

The rule here: take the publisher's own split when the API carries one (`content`, the
operative text, for United States Code and federal rules sections), and otherwise cut the
served heading and the served `history` string, which the section record carries as its own
field, off the body. Whatever still looks like apparatus afterwards REFUSES the section: a
benchmark can afford to lose a candidate, it cannot afford a gold that is not law.
"""

from __future__ import annotations

import re

# Corpora whose bodies the API splits into `content`, `sourceCredit` and `notes`. A body of one
# of these without `content` is refused rather than read from `plain`, which holds the notes.
SPLIT_PREFIXES = ("USC_", "FRULES_")

# Labels a publisher prints in front of the history string.
_HISTORY_LABEL = re.compile(
    r"(?:SECTION HISTORY|History\s*[.:]?\s*[-—]?|HISTORY:|Source:|Credits?:|"
    r"Formerly:|Note:\s*Source\s*[-–—]|NOTE:)\s*$",
    re.I,
)

# Trailing apparatus when the record carries no history string (or the body prints a
# different one). Each is anchored at the end of the text and removed repeatedly.
_TAIL_PATTERNS = [
    # "(Source: P.A. 103-592, eff. 1-1-25.)", "(Added Nov. 3, 1987.)", "(Sec. 15 added ...)",
    # "(As amended November 4, 1924 ...)", "(History: As Amended ...)", "(L. 2019 H.B. 126)",
    # "(Added to NRS by 1957, 336; A 1967, 474)", "(1970 (56) 2684; 1971 (57) 315.)"
    re.compile(
        r"\s*\((?:Source|Added|Adopted|Amended|As amended|Effective|"
        r"Sec\.\s*\d+\w*\s+(?:added|amended)|Subdivision\s\(\w+\)\s+(?:added|amended)|History|"
        r"Formerly|L\.\s*\d{4}|Added to NRS|\d{4}\s*\(\d+\)|Res\.)\b[^()]*(?:\([^()]*\)[^()]*)*\)"
        r"\.?\s*$",
        re.I,
    ),
    # "[ 1973 c 20 s 3.]", "[Effective - 27 Feb 1945 , see footnote]", "[Adopted ... amended ...]",
    # "[1981 c.892 §23]", "[L 1963, c 116, pt of §1; ...]", "[1995 J.R. 27, ... vote Nov. 1998]",
    # Iowa's "[C73, §2001; C97, §2981; ... §561.20]": a closing bracket holding a year or a §.
    re.compile(
        r"\s*\[[^\[\]]*(?:\d{4}|§|Effective|amended|adopted|Acts|Laws|am\.)[^\[\]]*\]\s*$",
        re.I,
    ),
    # An inline label and everything after it, when it comes after the last sentence.
    re.compile(
        r"(?:(?<=[.;:)\]])|\n)\s*(?:History\s*[.:]|History\.\s*[-—]|Source:|"
        r"SECTION HISTORY|Text as Ratified on:|Effective:|Formerly:|Credits?:|"
        r"Cross[- ]references?\s*[:.]|NOTE:|Note:\s*Source|Code 1950,|(?:Amended|Added) by Acts\s\d{4},|(?:Amended|Added|Adopted) by State Question No\.|"
        # New Jersey "L.1972, c.45, s.59:9-3; amended by ...", Oklahoma "R.L. 1910, Sec. 920."
        r"(?<!P\.)L\.\s?\d{4},\s?c\.|R\.L\.\s?\d{4},|Laws\s\d{4},\s?(?:c|ch)\.)[\s\S]*$"
    ),
    # New Jersey runs the session-law tag onto the last word: "... under this act L.1972, c.45".
    re.compile(
        r"\s+L\.\s?\d{4},\s?c\.\s?\d+"
        r"(?:[\s,;.:()\u00a7\d\-]|s\.|c\.|L\.|eff\.?|amended by|sec\.)*$",
        re.I,
    ),
    # New Jersey's amendment list with no session-law tag first: "... of N.J.S.2C:39-1. amended
    # 1981, c.363, s.1; 1983, c.479, s.1."
    re.compile(
        r"(?<=[.;:])\s+[Aa]mended\s\d{4},\s?c\.\s?\d+"
        r"(?:[\s,;.:()\u00a7\d\-]|s\.|c\.|L\.|eff\.?|sec\.)*$"
    ),
    # Mississippi's regulation stamp: "35.IV.05.03 revised effective July 1, 2009".
    re.compile(
        r"\s+\d[\w.]*\s+(?:revised|adopted|amended) effective [A-Z][a-z]+\.? \d{1,2}, \d{4}\.?\s*$"
    ),
    # New Hampshire closes each article with its adoption and amendment dates: "... preserved.
    # June 2, 1784", "... Amended 1974 ... November 7, 2006".
    re.compile(
        r"(?<=[.;:])\s+(?:(?:Amended|Adopted)\b[^.]{0,200}?)?(?:\d{4}[;,]\s*)?"
        r"(?:[A-Z][a-z]+\.? \d{1,2}, \d{4}[.;,]?\s*)+$"
    ),
    # A bare label left as the last line (Nebraska's "\n\nSource").
    re.compile(r"\n\s*(?:Source|History|Annotations?|Notes?)\s*[.:]?\s*$", re.I),
    # The next part's heading run on after the last sentence: "LEGISLATIVE DEPARTMENT",
    # "ARTICLE II. APPEALS FROM JUDGMENTS AND ORDERS ...", "SECCIÓN 2 DEFINICIONES".
    re.compile(r"(?<=[.;:\]])\s+(?=(?:[^a-z]*\b[A-ZÁÉÍÓÚÑ]{3,}\b){2})[^a-zá-úñ]{6,}$"),
]

# Apparatus that may sit anywhere. Any of these left in the text refuses the section.
_REFUSE = [
    (
        "case_annotation",
        re.compile(
            r"\bv\.\s[^\n]{0,120}?\b\d{1,4}\s(?:Neb\.|Haw\.|H\.|N\.W\.\s?[23]d|P\.\s?[23]d|"
            r"So\.\s?[23]d|S\.E\.\s?2d|N\.E\.\s?[23]d|A\.\s?[23]d|S\.W\.\s?[23]d|U\.S\.|F\.\s?[234]d)\s\d"
        ),
    ),
    (
        "annotation_reporter",
        re.compile(r"\b\d{1,4}\s(?:Neb\.|Haw\.|H\.)\s\d{1,4},\s\d{1,4}\s(?:N\.W\.|P\.)"),
    ),
    (
        "notes",
        re.compile(
            r"Historical and Revision Notes|Editorial Notes|Statutory Notes|Executive Documents|"
            r"Committee (?:Note|Comment)|Official Note\b|Editor'?s Note|Reporter'?s (?:Note|Comment)|"
            r"Advisory Committee|Comment to|Annotations?\b|(?:\A|(?<=\n)|(?<=[.;:)]\s)|(?<=\())\s*Cross[- ]references?\s*[:.]|"
            r"Immediately preceding text appears|SECTION HISTORY|Reviser'?s note",
            re.I,
        ),
    ),
    # Found by the round-2 post-run hand validation (2026-11-30), each in a gold or passage:
    # Connecticut prints annotations that name no case, only "142 CA 684", "Cited. 43 CS 431",
    # "317 C. 565"; Pennsylvania's history parenthetical "(June 23, 1982, P.L.617, No.174, eff.
    # 60 days; ...)" is followed by "1995 Amendment." and "References in Text." notes; South
    # Carolina's court rules close with "Note:" and "Notes to 1994 Amendment:".
    (
        "case_annotation_unnamed",
        re.compile(r"\b\d{1,3} (?:CA|CS|C\.) \d{1,4}(?=[.;,])|\bCited\. \d{1,3} (?:CA|CS|C\.) "),
    ),
    (
        "amendment_notes",
        re.compile(
            r"\([A-Z][a-z]{2,8}\.? \d{1,2}, \d{4}, P\.L\.\s?\d+, No\.\s?\d+|"
            r"\bReferences in Text\.|(?:^|(?<=[.)]\s))\d{4} Amendments?\.\s|"
            r"\bNotes? to (?:the )?\d{4} Amendments?\b|(?:^|\n)\s*Notes?:\s*(?:\n|$)",
            re.M,
        ),
    ),
    ("signature_block", re.compile(r"I attest to the accuracy|Date:\s*\d{4}\.\d{2}\.\d{2}")),
    ("history_label", re.compile(r"(?:^|\n|[.;)]\s|\()(?:History|Source)\s*[:.]\s", re.I)),
    # Editorial apparatus seen in a read of every jurisdiction's trimmed text on 2026-11-30:
    # eCFR finding-aid and amendment notes, CFR authority and FR citations, OMB control
    # numbers, Maine and Delaware session-law tags, Iowa cross-reference lists, Texas
    # transition notes, Pennsylvania Bulletin citations, court-rule comments and adoption
    # histories, and page footers.
    (
        "editorial",
        re.compile(
            r"Finding Aids section|Link to an amendment published at|\[\d+ FR \d+|\(Authority:|"
            r"control number \d{4}-\d{4}|Referred to in\b|TRANSITION PROVISION|See Appendix|"
            r"\bDel\. Laws\b|\(L\. \d{4}|\[PL \d{4}|\bPa\.B\. \d+|\bSee also\b|\bSee, e\.g\.|"
            r"\bamended rule\b|\bComments?\b(?! period)|(?:\d+ N\.C\. \d+; ){2}|"
            r"(?:adopted|amended)[^.]{0,80}?effective [A-Z][a-z]+\.? \d{1,2}, \d{4}|"
            r"\beff\. [A-Z][a-z]{2}\.? \d{1,2}, \d{4}|\nRule [\d.]+ - \d+\s*$|"
            r"(?:\n|^)(?:\d{4}; )?(?:[A-Z][a-z]+ \d{1,2}, \d{4}; )+[A-Z][a-z]+ \d{1,2}, \d{4}\s*$|"
            r"\*Words \"|appear in original rolls|^Table \d+ to §|^Article - "
        ),
    ),
    # A body that begins in the middle of a sentence lost its first words upstream.
    ("starts_mid_sentence", re.compile(r"^[a-z]")),
    # Washington prints each version of a section in turn, "(Effective until January 1, 2028.)"
    # and then the next: no single text is the law.
    ("stacked_versions", re.compile(r"\((?:Effective|Expires|Contingent)\b[^()]{0,80}\)")),
    # New Jersey prints the session law's own numbering ("10. a. Any person ..."), not the code's.
    ("session_law_numbering", re.compile(r"^\d+\.\s+[a-z]\.\s")),
    # Page furniture of a printed PDF ("Revisado ... Página 2 de 21").
    ("page_footer", re.compile(r"\bP[áa]gina \d+ de \d+|\bPage \d+ of \d+")),
    (
        "session_law_list",
        re.compile(
            r"(?:\b(?:ch\.|c\.|Acts|P\.L\.|SL|L\.)\s*\d[\w.-]*[,;]?\s*(?:§+\s*[\w.-]+[,;]?\s*)?"
            r"(?:\d{4}|eff\.)[^.]{0,40}[;,]\s*){3,}"
        ),
    ),
]

_SPACE = re.compile(r"\s+")


def _squash(s: str) -> str:
    return _SPACE.sub(" ", s).strip()


def heading_of(sec: dict) -> str:
    """The caption the section record serves, with the citation in front of it removed."""
    for key in ("sectionTitle", "title"):
        raw = (sec.get(key) or "").strip()
        if not raw:
            continue
        for cite in (sec.get("citation"), sec.get("citationShort"), sec.get("displayLabel")):
            if cite and raw.startswith(cite):
                raw = raw[len(cite) :]
                break
        raw = re.sub(r"^\s*(?:§+\s*[\w.\-]+|Sec(?:tion)?\.?\s*[\w.\-]+)?\s*[.:\-—]?\s*", "", raw)
        # The publisher's own label in front of the caption: "34-402 QUALIFICATIONS OF
        # ELECTORS.", "Rule 23. Damages for Delay", "WAC 132S-100-205. Abusive of others".
        raw = _LEAD_LABEL.sub("", raw, count=1)
        raw = raw.strip().rstrip(".")
        if raw and raw != sec.get("citation"):
            return raw
    return ""


# Labels a publisher prints in front of a section: "RCW 72.66.012", "§23-5A-1.", "Sec. 209.",
# "Section 172", "Article XI, Section 5.", "(35 ILCS 105/3-55) (from Ch. 120, par. 439.3-55)".
_LEAD_LABEL = re.compile(
    r"^(?:\([^()]{1,60}\)\s*)*(?:(?:RCW|NRS|ORS|IC|KRS|MCL|WAC)\s+[\w.\-/]+|§+\s*[\w.\-–]+|"
    r"Sec(?:tion)?\.?\s*[\w.\-–]+|Article\s+[\w]+,\s*Section\s+[\w]+|Rule\s+[\w.\-]+|"
    r"\d+[\w]*(?:[.\-–:][\w]+)+)\s*[.:]?\s*",
    re.I,
)
# Labels that are never the law's own first word, so a second one can be cut.
_NAMED_LABELS = ("Rule ", "Section ", "Sec. ", "§", "WAC ", "RCW ")


# Captions the record does not carry: an all-capitals caption ("CLASSIFICATION OF MUNICIPAL
# FUNCTIONS. (a) ...") and Kentucky's "Property to be assessed ... -- Punishment of ... . ".
_CAPS_CAPTION = re.compile(r"^[A-Z][A-Z0-9 ,;'&()\-]{3,150}\.\s+(?=\S)")
_DASHED_CAPTION = re.compile(r"^[A-Z][^.\n]{0,200}? -- [^.\n]{0,200}\.\s+(?=[A-Z(])")
# A heading that is only a citation: "AK Const., Article XI, Section 7".
_UNCAPTIONED = re.compile(r"Const\.?,?\s+(?:Article|Art\.|ch\.)\s*\w+,\s*(?:Section|§)\s*\w+\.?$")
_CAPTION_IN_BODY_CONSTITUTIONS = frozenset(
    {"AK_", "AR_", "KS_", "ME_", "MO_", "NV_", "OR_", "SC_", "WV_"}
)


def _strip_head(text: str, sec: dict) -> str:
    heading = heading_of(sec)
    history = (sec.get("history") or "").strip()
    t = text.lstrip()
    # Ohio prints the effective-date history line in front of the body.
    if history and _squash(t).startswith(_squash(history)):
        t = t[t.find(history.split()[-1]) + len(history.split()[-1]) :].lstrip()
    label = _LEAD_LABEL.match(t)
    if label and label.end() < len(t):
        rest = t[label.end() :].lstrip()
        # Keep a bare number that is really a subsection or paragraph label, e.g. "1. A person".
        if not re.match(r"^\d+\.\s", t) or (heading and rest.lower().startswith(heading.lower())):
            t = rest
            # Oregon's evidence code: "40.160 Rule 403. Exclusion of relevant evidence ...".
            second = _LEAD_LABEL.match(t)
            if second and second.end() < len(t) and t.startswith(_NAMED_LABELS):
                t = t[second.end() :].lstrip()
    # The heading is cut once, and only when punctuation or a line break ends it: Virginia's
    # "Further relief based on ..." begins with its own caption as the first words of the law.
    # Vermont, New Mexico and Utah print the caption in brackets: "[Hunting; fowling and fishing]".
    bracket = re.match(r"\[[^\[\]\d]{1,200}\]\s*", t)
    if bracket and bracket.end() < len(t):
        t = t[bracket.end() :]
    if heading:
        # Arizona prints the caption and then the label: "Bills of attainder; ... Section 25. No".
        cut = re.match(
            re.escape(heading).replace(r"\ ", r"\s+")
            + r"(?:\s*[.:—]\s*|\s*\n\s*|\s+(?=Section\s+\w+\.))",
            t,
            re.I,
        )
        if cut and cut.end() < len(t):
            t = t[cut.end() :].lstrip()
            label = _LEAD_LABEL.match(t)
            if label and label.end() < len(t) and t.startswith(_NAMED_LABELS):
                t = t[label.end() :].lstrip()
    # Rhode Island's "Rule 702. Testimony by Experts. — If ..." reaches us as "— If ...".
    t = re.sub(r"^[—–]\s*", "", t)
    for caption in (_CAPS_CAPTION, _DASHED_CAPTION):
        cut = caption.match(t)
        if cut:
            t = t[cut.end() :].lstrip()
            break
    return t


def _strip_tail(text: str, sec: dict) -> str:
    t = text.rstrip()
    history = (sec.get("history") or "").strip()
    if history:
        squashed, hist = _squash(t), _squash(history)
        # Brackets and parentheses vary between the body and the record ("[ 1973" vs "[1973").
        loose = re.escape(hist).replace(r"\ ", r"\s*")
        m = re.search(r"\s*(?:" + loose + r")\s*$", t)
        if m is None:
            # The body may bracket a history the record serves bare ("[1981 c.892 §23]").
            inner = re.escape(hist.strip("[]() .")).replace(r"\ ", r"\s*")
            m = re.search(r"\s*[\[(]\s*" + inner + r"\s*\.?\s*[\])]\.?\s*$", t)
        if m is not None and m.start() > 0:
            t = t[: m.start()].rstrip()
            label = _HISTORY_LABEL.search(t)
            if label:
                t = t[: label.start()].rstrip()
        elif squashed.endswith(hist):
            t = t[: len(t) - len(history)].rstrip()
    for _ in range(4):
        before = t
        for pat in _TAIL_PATTERNS:
            m = pat.search(t)
            if m and m.start() > len(t) // 4:
                t = t[: m.start()].rstrip()
        if t == before:
            break
    return t


def law_text(act_id: str, sec: dict, body: dict) -> tuple[str | None, str]:
    """`(text, how)`: the law alone and how it was taken, or `(None, why refused)`."""
    content = (body.get("content") or "").strip()
    if content:
        return content, "content"
    if act_id.startswith(SPLIT_PREFIXES):
        return None, "split_corpus_without_content"
    plain = body.get("plain") or ""
    if not plain.strip():
        return None, "empty"
    # Some constitution records carry no caption ("AK Const., Article XI, Section 7"), yet the
    # body opens with one ("Restrictions The initiative ...", "Judge not to charge jury ... .
    # Judges shall"), with nothing to tell it from the first sentence of the law. Measured on
    # the round-2 frame (2026-11-30): these states do it; HI, IN, LA, ND, NJ and TN do not.
    if (
        act_id[7:10] in _CAPTION_IN_BODY_CONSTITUTIONS
        and act_id.startswith("SCONST_")
        and _UNCAPTIONED.search(heading_of(sec))
    ):
        return None, "uncaptioned_constitution"
    text = _strip_tail(_strip_head(plain, sec), sec)
    for why, pat in _REFUSE:
        if pat.search(text):
            return None, why
    return text, "plain_trimmed"
