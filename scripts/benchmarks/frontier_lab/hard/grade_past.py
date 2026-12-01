"""Grader for P_past (past text). A figure with its unit, compared after normalization.

"$10,000" = "10,000 dollars" = "$10000" = "ten thousand dollars";
"10 percent" = "10%" = "ten percent"; "ninety days" = "90 days".
The unit must match (dollars, percent, or the time unit). A bare number with no unit never passes
a figure that has one.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_UNITS_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}  # fmt: skip
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}  # fmt: skip
_SCALES = {"hundred": 100, "thousand": 1000, "million": 10**6, "billion": 10**9, "trillion": 10**12}
NUMWORD = "|".join(sorted([*_UNITS_ONES, *_TENS, *_SCALES], key=len, reverse=True))

_TIME_UNITS = {
    "day": "day", "week": "week", "month": "month", "year": "year", "hour": "hour",
    "minute": "minute",
}  # fmt: skip


def words_to_number(text: str) -> Decimal | None:
    toks = [t for t in re.split(r"[\s\-]+", text.lower().strip()) if t and t != "and"]
    if not toks:
        return None
    total = Decimal(0)
    cur = Decimal(0)
    for t in toks:
        if t in _UNITS_ONES:
            cur += _UNITS_ONES[t]
        elif t in _TENS:
            cur += _TENS[t]
        elif t == "hundred":
            cur = (cur or Decimal(1)) * 100
        elif t in _SCALES:
            total += (cur or Decimal(1)) * _SCALES[t]
            cur = Decimal(0)
        else:
            return None
    return total + cur


def _num(text: str) -> Decimal | None:
    text = text.strip().replace(",", "")
    try:
        return Decimal(text)
    except InvalidOperation:
        return words_to_number(text)


_MULT = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
_AMT = rf"(\d[\d,]*(?:\.\d+)?|(?:{NUMWORD})(?:[\s\-]+(?:{NUMWORD}|and))*)"
_MONEY_SYM = re.compile(r"^\$\s*(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion|trillion)?$")
_MONEY_WORD = re.compile(
    rf"^{_AMT}\s*(thousand|million|billion|trillion)?\s*(?:dollars?|usd)$"
)
_PERCENT = re.compile(rf"^{_AMT}\s*(?:percent|per\s*cent|per\s*centum|%)$")
_PERIOD = re.compile(
    rf"^{_AMT}[\s\-]+(?:calendar[\s\-]+)?(days?|weeks?|months?|years?|hours?|minutes?)(?:[\s\-]+period)?$"
)


def parse_figure(s: str) -> tuple[str, str, str] | None:
    """Return (kind, unit, canonical value) or None. kind in money, percent, period."""
    if not isinstance(s, str):
        return None
    t = s.strip().lower().strip(" .;,\"'")
    t = re.sub(r"\s+", " ", t)
    t = t.replace(" ", " ").replace(" ", " ")
    t = re.sub(r"^(?:about|approximately)\s+", "", t)
    m = _MONEY_SYM.match(t)
    if m:
        v = _num(m.group(1))
        if v is None:
            return None
        if m.group(2):
            v *= _MULT[m.group(2)]
        return ("money", "usd", format(v.normalize(), "f"))
    m = _MONEY_WORD.match(t)
    if m:
        v = _num(m.group(1))
        if v is None:
            return None
        if m.group(2):
            v *= _MULT[m.group(2)]
        return ("money", "usd", format(v.normalize(), "f"))
    m = _PERCENT.match(t)
    if m:
        v = _num(m.group(1))
        return None if v is None else ("percent", "percent", format(v.normalize(), "f"))
    m = _PERIOD.match(t)
    if m:
        v = _num(m.group(1))
        if v is None:
            return None
        return ("period", _TIME_UNITS[m.group(2).rstrip("s")], format(v.normalize(), "f"))
    return None


def grade(item: dict, parsed: dict | None) -> str:
    if not isinstance(parsed, dict) or "answer" not in parsed:
        return "FORMAT_ERROR"
    ans = parsed["answer"]
    if ans is None:
        return "ABSTAIN"
    if not isinstance(ans, (str, int, float)) or isinstance(ans, bool):
        return "FORMAT_ERROR"
    if isinstance(ans, (int, float)):
        return "FAIL"  # a bare number has no unit
    if not ans.strip():
        return "ABSTAIN"
    gold = parse_figure(item["gold"]["figure"])
    if gold is None:
        return "FORMAT_ERROR"
    got = parse_figure(ans)
    if got is None:
        return "FAIL"
    return "PASS" if got == gold else "FAIL"
