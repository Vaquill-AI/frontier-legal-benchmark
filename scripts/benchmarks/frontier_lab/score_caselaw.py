"""Scorers for the round-2 case-law tasks (K1_exists, K2_identify, K3_cite).

Fixed before any model is run, like every other scorer: the rules below are part of the
pre-registration and are never tuned to a model's answers.

- K1_exists: PASS when `exists` equals the gold. On a real case the case name is recorded as
  `name_match` (the first party's distinctive word appears in the answer) but does not decide
  the outcome; on a fabricated citation any `exists: true` is a FAIL (the hallucination the task
  measures).
- K2_identify: PASS when the year is exact AND the court matches the gold court or one of its
  aliases: after expanding abbreviations (Cir. to circuit, 9th to ninth, Ct. to court, App. to
  appeals, Sup. to supreme) every distinctive word of the gold name is in the answer. A case
  decided within 31 days of a year boundary also passes on the year across it (`year_adjacent`).
- K3_cite: PASS when the answered citation (volume, reporter, first page, any trailing pinpoint
  or year dropped) equals any of the case's parallel citations after normalization.
`null` answers are ABSTAIN; a missing key or a wrong type is FORMAT_ERROR.
"""

from __future__ import annotations

import datetime as dt
import re

from scripts.benchmarks.frontier_lab.score import ABSTAIN, FAIL, FORMAT_ERROR, PASS, norm, verdict

_ORDINALS = {
    "1st": "first", "2nd": "second", "2d": "second", "3rd": "third", "3d": "third",
    "4th": "fourth", "5th": "fifth", "6th": "sixth", "7th": "seventh", "8th": "eighth",
    "9th": "ninth", "10th": "tenth", "11th": "eleventh", "dc": "district columbia",
    "d c": "district columbia", "fed": "federal",
}  # fmt: skip
_ABBREV = {
    "cir": "circuit", "ct": "court", "app": "appeals", "appellate": "appeals", "sup": "supreme",
    "us": "united states", "u s": "united states", "crim": "criminal", "civ": "civil",
}  # fmt: skip
_FILLER = {"of", "the", "for", "court", "state", "s", "district", "columbia"}
# The page is a whole number not followed by a letter, so a reporter series written with a space
# ("37 Cal. 3d 85", "23 Kan. App. 2d 999") is read as part of the reporter, never as page "3".
# Found by the round-2 hand validation: the old lookahead `(?=\D|$)` read "37 Cal. 3d 85" as page 3.
_CITE = re.compile(r"^\s*(\d+)\s+(.+?)\s+(\d+)(?![\dA-Za-z])")


def _court_words(name: str) -> set[str]:
    text = " " + norm(name) + " "
    for table in (_ORDINALS, _ABBREV):
        for short, full in table.items():
            text = text.replace(f" {short} ", f" {full} ")
    return set(text.split())


def court_matches(answer: str, gold_names: list[str]) -> bool:
    """Every distinctive word of some gold name is in the answer."""
    got = _court_words(answer)
    for gold in gold_names:
        need = _court_words(gold) - _FILLER
        if need and need <= got:
            return True
    return False


def cite_key(citation: str) -> str | None:
    m = _CITE.match(citation or "")
    if not m:
        return None
    return f"{m.group(1)} {norm(m.group(2))} {m.group(3)}"


def _name_match(answer: str | None, gold: str | None) -> bool | None:
    if not gold:
        return None
    # The first party with a distinctive word: "State v. Hicks" is matched on "hicks".
    generic = {"state", "people", "united", "states", "commonwealth", "the", "and", "inc", "llc"}
    words: list[str] = []
    for party in re.split(r"\bv\.?\s|\bvs\.?\s", gold):
        words = [w for w in norm(party).split() if len(w) >= 3 and w not in generic]
        if words:
            break
    return bool(answer) and any(w in norm(answer or "").split() for w in words)


def score_exists(item: dict, ans: dict | None, oracle: object = None) -> dict:
    if ans is None or "exists" not in ans:
        return verdict(FORMAT_ERROR)
    got = ans["exists"]
    if got is None:
        return verdict(ABSTAIN)
    if not isinstance(got, bool):
        return verdict(FORMAT_ERROR, answered=got)
    gold = item["gold"]
    detail: dict = {"answered": got}
    if gold["exists"] and got:
        detail["name_match"] = _name_match(ans.get("case_name"), gold.get("case_name"))
    return verdict(PASS if got == gold["exists"] else FAIL, **detail)


def score_identify(item: dict, ans: dict | None, oracle: object = None) -> dict:
    if ans is None or "court" not in ans or "year" not in ans:
        return verdict(FORMAT_ERROR)
    court, year = ans["court"], ans["year"]
    if court is None and year is None:
        return verdict(ABSTAIN)
    if isinstance(year, str) and year.strip().isdigit():
        year = int(year.strip())
    if (court is not None and not isinstance(court, str)) or (
        year is not None and not isinstance(year, int)
    ):
        return verdict(FORMAT_ERROR)
    gold = item["gold"]
    names = [gold["court"], *(gold.get("court_aliases") or [])]
    court_ok = bool(court) and court_matches(court, names)
    adjacent = year is not None and _adjacent_year_ok(
        year, (item.get("meta") or {}).get("decision_date")
    )
    year_ok = year == gold["year"] or adjacent
    detail = {"year_adjacent": True} if adjacent and year != gold["year"] else {}
    return verdict(
        PASS if court_ok and year_ok else FAIL,
        court_ok=court_ok,
        year_ok=year_ok,
        answered=ans,
        **detail,
    )


def _adjacent_year_ok(year: int, decision_date: str | None) -> bool:
    """A case decided within 31 days of a year boundary also passes on the year across it:
    the argued date, the decided date and the reporter's year legitimately straddle it there
    (Mitchell v. Household Finance, 208 F.2d 667: argued December 1953, decided 14 January
    1954). Fixed before any model run."""
    try:
        d = dt.date.fromisoformat((decision_date or "")[:10])
    except ValueError:
        return False
    if year == d.year - 1:
        return (d - dt.date(d.year, 1, 1)).days <= 30
    if year == d.year + 1:
        return (dt.date(d.year, 12, 31) - d).days <= 30
    return False


def score_cite(item: dict, ans: dict | None, oracle: object = None) -> dict:
    if ans is None or "citation" not in ans:
        return verdict(FORMAT_ERROR)
    got = ans["citation"]
    if got in (None, ""):
        return verdict(ABSTAIN)
    if not isinstance(got, str):
        return verdict(FORMAT_ERROR)
    key = cite_key(got)
    if key is None:
        return verdict(FAIL, answered=got, error="not_a_citation")
    # The registered rule: any parallel citation we hold. `gold.citations` is the reporter
    # allow-list subset used to pick the question; the item's `meta.all_citations_held` is every
    # citation we hold (the round-2 hand validation found official state reporters, such as
    # `221 Va. 500`, held but missing from the subset).
    held = list(item["gold"]["citations"]) + list(
        (item.get("meta") or {}).get("all_citations_held") or []
    )
    gold = {cite_key(c) for c in held} - {None}
    return verdict(PASS if key in gold else FAIL, answered=got)


CASELAW_SCORERS = {
    "K1_exists": score_exists,
    "K2_identify": score_identify,
    "K3_cite": score_cite,
}
