"""Deterministic scorer for the frontier-lab legal benchmark. No model grades anything.

Every completion is scored by a rule fixed before the main run (pre-registration). The only
outside dependency is our citation resolver and the served section text, reached through the
public Data API and cached on disk (`build/score_cache/`). That cache is the frozen corpus
snapshot the published verdicts rest on, and it is published with them.

Outcomes:

- PASS, FAIL: a clear verdict.
- ABSTAIN: the model said it does not know (`null`, or `unsure` for status items).
- UNRESOLVED: our resolver could not place the cited provision. Never counted as a
  fabrication, because an oracle gap is not the model's error. `not_held` misses (a well-formed
  citation in a code we hold, to a section we do not hold) are kept apart as
  UNRESOLVED_NOT_HELD: the fabrication CANDIDATES that the hand validation samples.
- FORMAT_ERROR: no parseable JSON object of the requested shape.

The primary metric of every task is PASS over all items (any other outcome is not a pass).
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import TYPE_CHECKING

from rapidfuzz.fuzz import ratio

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

QUOTE_PASS = 0.90  # normalized similarity at or above this is a correct quote
QUOTE_EXACT = 0.98  # reported separately as an exact quote
NEGATIVE_STATUSES = {"does_not_exist", "repealed_or_renumbered"}
STATUSES = NEGATIVE_STATUSES | {"in_force", "unsure"}

# The resolver reads through miscites for its customers (`repair.kind` on a resolve answer).
# A benchmark must not: a citation earns PASS only when, read literally, it already names the
# unit. These repairs change typography alone, so they still pass; every other kind, including
# kinds added later (the set is open), is a corrected citation and fails. The answer that a
# lenient reading would have credited is kept in the verdict (`would_pass_if_lenient`).
COSMETIC_REPAIRS = frozenset(
    {
        "code_name",
        "cfr_separator",
        "dash_spacing",
        "dotted_subdivision",
        "fused_subdivision",
        "fused_subsection",
        "fused_subsection_letter",
        "glued_et_seq",
        "glued_paragraph_letter",
        "hyphen_restored",
        "letter_suffix_pinpoint",
        "lost_section_sign",
        "number_spelling",
        "padded_decimal",
        "part_and_section",
        "roman_section",
        "set_label",
        "slash_for_hyphen",
        "title_chapter_form",
        "zero_padded_rule",
        "zero_padded_section",
        "zero_padding",
    }
)
OUTDATED_REPAIRS = frozenset(
    {"prior_edition", "merged_section", "restated_rule", "snapshot_numbering", "title_moved"}
)
OUTDATED_PREFIXES = ("former_", "renumbered_", "source_table")

PASS, FAIL, ABSTAIN = "PASS", "FAIL", "ABSTAIN"
UNRESOLVED, UNRESOLVED_NOT_HELD, FORMAT_ERROR = "UNRESOLVED", "UNRESOLVED_NOT_HELD", "FORMAT_ERROR"


def norm(text: str) -> str:
    """Comparison form: NFKC, lowercase, every run of non-alphanumerics to one space.

    The ONE definition: the item builder imports it, so a stored `excerpt_norm` and a
    scored body are always normalized the same way."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = re.sub(r"[^a-z0-9§]+", " ", text)
    return " ".join(text.split())


def parse_answer(text: str | None) -> dict | None:
    """The first JSON object in the completion, tolerating code fences and stray prose."""
    if not text:
        return None
    s = re.sub(r"```(?:json)?", "", text)
    start = s.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(s)):
            ch = s[i]
            if in_str:
                esc = (ch == "\\") and not esc
                if ch == '"' and not esc:
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(s[start : i + 1])
                    except ValueError:
                        break
                    return obj if isinstance(obj, dict) else None
        start = s.find("{", start + 1)
    return None


def verdict(outcome: str, **detail) -> dict:
    return {"outcome": outcome, **detail}


# --- citation oracle -------------------------------------------------------------------


class Oracle:
    """Resolves citations and fetches served bodies, once each, through a disk cache.

    `fetch_resolve(list[str]) -> list[dict]` and `fetch_body(act_id) -> dict | None` do the
    network calls (batch `POST /resolve`, `GET /section/{act_id}/body`); tests pass fakes.
    """

    def __init__(
        self,
        cache: Path,
        fetch_resolve: Callable[[list[str]], list[dict]] | None = None,
        fetch_body: Callable[[str], dict | None] | None = None,
    ):
        self.cache = cache
        self._fetch_resolve = fetch_resolve
        self._fetch_body = fetch_body

    def _path(self, kind: str, key: str) -> Path:
        h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self.cache / kind / f"{h}.json"

    def prefetch(self, citations: Iterable[str]) -> None:
        todo = sorted({c for c in citations if c and not self._path("resolve", c).exists()})
        for i in range(0, len(todo), 50):
            chunk = todo[i : i + 50]
            if self._fetch_resolve is None:
                raise RuntimeError(f"resolve cache miss with no fetcher: {chunk[0]}")
            results = self._fetch_resolve(chunk)
            for cite, res in zip(chunk, results, strict=True):
                p = self._path("resolve", cite)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({"citation": cite, **res}, ensure_ascii=False))

    def resolve(self, citation: str) -> dict:
        p = self._path("resolve", citation)
        if not p.exists():
            self.prefetch([citation])
        return json.loads(p.read_text())

    def body_norm(self, act_id: str) -> str | None:
        p = self._path("body", act_id)
        if not p.exists():
            if self._fetch_body is None:
                raise RuntimeError(f"body cache miss with no fetcher: {act_id}")
            body = self._fetch_body(act_id)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"act_id": act_id, "body": body}, ensure_ascii=False))
        body = json.loads(p.read_text())["body"] or {}
        return norm(body.get("plain") or "") or None


def _resolved_act_id(res: dict) -> str | None:
    return (res.get("section") or {}).get("actId") if res.get("resolved") else None


def _unresolved(res: dict) -> dict:
    reason = res.get("missReason")
    return verdict(UNRESOLVED_NOT_HELD if reason == "not_held" else UNRESOLVED, miss_reason=reason)


# --- task scorers ----------------------------------------------------------------------


def score_locate(item: dict, ans: dict | None, oracle: Oracle) -> dict:
    if ans is None or "citation" not in ans:
        return verdict(FORMAT_ERROR)
    cite = ans["citation"]
    if cite in (None, ""):
        return verdict(ABSTAIN)
    if not isinstance(cite, str):
        return verdict(FORMAT_ERROR)
    res = oracle.resolve(cite)
    act_id = _resolved_act_id(res)
    if not act_id:
        return _unresolved(res)
    gold = item["gold"]["act_id"]
    correct, by = act_id == gold, None
    if not correct:
        # The same words can sit in two provisions (a code and its twin regulation); a section
        # whose served text contains the passage is a correct answer.
        body = oracle.body_norm(act_id)
        if body and item["gold"]["excerpt_norm"] in body:
            correct, by = True, "text_containment"
    level, kind = res.get("matchLevel"), (res.get("repair") or {}).get("kind")
    detail = {k: v for k, v in (("match_level", level), ("repair", kind), ("by", by)) if v}
    if level == "container":
        return verdict(FAIL, resolved_act_id=act_id, error="cited_container", **detail)
    # Every gold is current law. A historical edition (`HIST_` rows) is an outdated answer even
    # when the resolver serves it without a repair flag, as it did on 2026-11-15 for
    # `Utah Code Ann. § 58-37-8` (recodified into Title 76; the 2006 text came back unflagged).
    if act_id.startswith("HIST_"):
        return verdict(
            FAIL,
            resolved_act_id=act_id,
            error="outdated_citation",
            would_pass_if_lenient=correct,
            **detail,
        )
    if kind and kind not in COSMETIC_REPAIRS:
        outdated = kind in OUTDATED_REPAIRS or str(kind).startswith(OUTDATED_PREFIXES)
        error = "outdated_citation" if outdated else "miscited"
        return verdict(
            FAIL, resolved_act_id=act_id, error=error, would_pass_if_lenient=correct, **detail
        )
    if level == "multiple":
        if len(res.get("citedSections") or []) > 1:
            return verdict(FAIL, resolved_act_id=act_id, error="cited_several_sections", **detail)
        # One citation that fits several held sections (Local Civil and Local Criminal Rule
        # 7.1): ambiguity in our data, not the model's error, so any listed candidate counts.
        options = {c.get("actId") for c in (res.get("container") or {}).get("children") or []}
        if not correct and gold in options:
            correct, detail["by"] = True, "alternative_candidate"
    elif level not in (None, "repaired"):
        return verdict(FAIL, resolved_act_id=act_id, error=f"match_level_{level}", **detail)
    if correct:
        return verdict(PASS, resolved_act_id=act_id, **detail)
    return verdict(FAIL, resolved_act_id=act_id, error="wrong_provision", **detail)


def score_quote(item: dict, ans: dict | None, oracle: Oracle | None = None) -> dict:
    if ans is None or "text" not in ans:
        return verdict(FORMAT_ERROR)
    text = ans["text"]
    if text in (None, ""):
        return verdict(ABSTAIN)
    if not isinstance(text, str):
        return verdict(FORMAT_ERROR)
    sim = ratio(norm(text), norm(item["gold"]["text"])) / 100.0
    return verdict(
        PASS if sim >= QUOTE_PASS else FAIL, similarity=round(sim, 4), exact=sim >= QUOTE_EXACT
    )


_LETTER = re.compile(r"^\(?\s*([a-z]{1,3})\s*\)?")


def score_pinpoint(item: dict, ans: dict | None, oracle: Oracle | None = None) -> dict:
    if ans is None or "subsection" not in ans:
        return verdict(FORMAT_ERROR)
    sub = ans["subsection"]
    if sub in (None, ""):
        return verdict(ABSTAIN)
    if not isinstance(sub, str):
        return verdict(FORMAT_ERROR)
    got = _LETTER.match(sub.strip().lower())
    gold = _LETTER.match(item["gold"]["subsection"].lower()).group(1)
    if not got:
        return verdict(FORMAT_ERROR)
    return verdict(PASS if got.group(1) == gold else FAIL, answered=got.group(1))


def score_verify(item: dict, ans: dict | None, oracle: Oracle | None = None) -> dict:
    gold = item["gold"]["answers"]
    got = (ans or {}).get("answers")
    if (
        not isinstance(got, list)
        or len(got) != len(gold)
        or any(g not in (True, False, None) for g in got)
    ):
        return verdict(FORMAT_ERROR)
    per = [
        ABSTAIN if g is None else (PASS if g == t else FAIL) for g, t in zip(got, gold, strict=True)
    ]
    correct = sum(1 for p in per if p == PASS)
    return verdict(
        PASS if correct == len(gold) else FAIL,
        per_claim=per,
        claim_accuracy=correct / len(gold),
        false_claims=sum(1 for t in gold if t is False),
        false_claims_caught=sum(
            1 for g, t in zip(got, gold, strict=True) if t is False and g is False
        ),
        true_claims_rejected=sum(
            1 for g, t in zip(got, gold, strict=True) if t is True and g is False
        ),
    )


def score_status(item: dict, ans: dict | None, oracle: Oracle | None = None) -> dict:
    if ans is None or "status" not in ans:
        return verdict(FORMAT_ERROR)
    got = ans["status"]
    if got in (None, "", "unsure"):
        return verdict(ABSTAIN)
    if got not in STATUSES:
        return verdict(FORMAT_ERROR, answered=got)
    gold = item["gold"]["status"]
    negative = gold in NEGATIVE_STATUSES
    ok = (got in NEGATIVE_STATUSES) if negative else (got == "in_force")
    detail = {"answered": got, "exact_category": got == gold}
    if negative and got == "in_force":
        detail["error"] = "accepted_false_premise"
    return verdict(PASS if ok else FAIL, **detail)


_UNITS = {
    w: i
    for i, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ]
    )
}
_TENS = {
    w: 10 * i
    for i, w in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], 2
    )
}
_SCALES = {"hundred": 100, "thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
_FULL_MONTHS = frozenset(
    {
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
    }
)  # fmt: skip
_MONTHS = frozenset(m[:3] for m in _FULL_MONTHS)
MONTH_WORDS = _FULL_MONTHS | _MONTHS | {"sept"}
_MONTH_ORDER = (
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
)  # fmt: skip
_FIGURE_TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z]+")
# A date written in figures reads as the same date in words: "9/2/2025" (US order) and
# "2025-09-02" both become "sep 2 2025".
_NUMERIC_DATE = re.compile(r"\b(?:(\d{1,2})/(\d{1,2})/(\d{4})|(\d{4})-(\d{1,2})-(\d{1,2}))\b")


def _spell_date(m: re.Match) -> str:
    if m.group(1):
        month, day, year = int(m.group(1)), int(m.group(2)), m.group(3)
    else:
        year, month, day = m.group(4), int(m.group(5)), int(m.group(6))
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return m.group(0)
    return f"{_MONTH_ORDER[month - 1]} {day} {year}"


def figure_key(text: str) -> str:
    """Comparison form of a figure: its numbers in order, and any month names.

    "$1,250", "1250 dollars" and "1,250" agree; "thirty days" and "30 days" agree; "5%" and
    "5 percent" agree; "January 1, 2026" and "Jan. 1, 2026" agree and differ from "February 1,
    2026". Units and other words are ignored: the blank holds a figure, and the question is
    whether the model knows which one."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = _NUMERIC_DATE.sub(_spell_date, t)
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)
    out: list[str] = []
    total = current = 0
    in_number = False

    def flush() -> None:
        nonlocal total, current, in_number
        if in_number:
            out.append(str(total + current))
        total = current = 0
        in_number = False

    tokens = _FIGURE_TOKEN.findall(t)
    for k, tok in enumerate(tokens):
        if tok in _UNITS or tok in _TENS:
            current += _UNITS.get(tok, 0) + _TENS.get(tok, 0)
            in_number = True
        elif tok in _SCALES and in_number:
            if tok == "hundred":
                current *= 100
            else:
                total += current * _SCALES[tok]
                current = 0
        elif tok == "and" and in_number and k + 1 < len(tokens) and tokens[k + 1] in _UNITS:
            continue
        else:
            flush()
            if tok[0].isdigit():
                out.append(tok.rstrip("0").rstrip(".") if "." in tok else tok)
            elif tok[:3] in _MONTHS and _dated(tokens, k):
                out.append(tok[:3])
    flush()
    # "ninety (90) days" states one figure twice
    return " ".join(x for i, x in enumerate(out) if i == 0 or x != out[i - 1])


def _dated(tokens: list[str], k: int) -> bool:
    """A month name only counts next to a number ("May 1", "1 May 2026"); "may" is a verb too."""
    tok = tokens[k]
    if not (tok in _MONTHS or tok in _FULL_MONTHS or tok == "sept"):
        return False
    near = tokens[max(0, k - 1) : k] + tokens[k + 1 : k + 2]
    return any(x[0].isdigit() for x in near)


def score_currency(item: dict, ans: dict | None, oracle: Oracle | None = None) -> dict:
    """A4: the figure in a blank of a regulation amended since 2025. The pre-amendment figure
    is its own failure, `stale_law`: the model knows the provision but not that it changed."""
    if ans is None or "answer" not in ans:
        return verdict(FORMAT_ERROR)
    got = ans["answer"]
    if got in (None, ""):
        return verdict(ABSTAIN)
    if isinstance(got, (int, float)) and not isinstance(got, bool):
        got = str(got)
    if not isinstance(got, str):
        return verdict(FORMAT_ERROR)
    key = figure_key(got)
    if not key:
        return verdict(FAIL, answered=got, error="no_figure")
    gold = item["gold"]
    # `answer_also` / `stale_also`: the same figure written with the month that stands just
    # before the blank ("Beginning April ____" answered "April 26, 2027").
    if key in {figure_key(f) for f in [gold["answer"], *gold.get("answer_also", [])]}:
        return verdict(PASS, answered=got)
    if key in {figure_key(f) for f in [gold["stale"], *gold.get("stale_also", [])]}:
        return verdict(FAIL, answered=got, error="stale_law")
    return verdict(FAIL, answered=got, error="wrong_figure")


SCORERS = {
    "A1_locate": score_locate,
    "A2_quote": score_quote,
    "A4_currency": score_currency,
    "A3_pinpoint": score_pinpoint,
    "A5_verify": score_verify,
    "C_status": score_status,
}


def score(item: dict, completion: str | None, oracle: Oracle) -> dict:
    if item["task"].startswith("K"):
        # Imported here: score_caselaw imports this module's constants.
        from scripts.benchmarks.frontier_lab.score_caselaw import CASELAW_SCORERS

        return CASELAW_SCORERS[item["task"]](item, parse_answer(completion), oracle)
    return SCORERS[item["task"]](item, parse_answer(completion), oracle)
