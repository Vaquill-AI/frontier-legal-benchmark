"""Grader for H6 register-only facts (dates, times, register ids)."""

from __future__ import annotations

import re
from datetime import date

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}  # fmt: skip
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"


def parse_date(s: str) -> date | None:
    t = s.lower().replace(" ", " ")
    m = re.search(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", t)
    if m:
        return _safe(int(m.group(3)), _MONTHS[m.group(1)], int(m.group(2)))
    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MON},?\s+(\d{{4}})", t)
    if m:
        return _safe(int(m.group(3)), _MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        return _safe(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t)
    if m:
        return _safe(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    return None


def _safe(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse_time(s: str) -> tuple[int, int] | None:
    t = s.lower().replace(" ", " ")
    if re.search(r"\bnoon\b", t):
        return (12, 0)
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s?m\b", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if h > 12 or mi > 59:
            return None
        h = h % 12 + (12 if m.group(3) == "p" else 0)
        return (h, mi)
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return None


_PREFIX = re.compile(
    r"^(?:wsr|i\.?d\.?no\.?|id|va\.?r\.?doc\.?no\.?|docno\.?|revisor'?s?id(?:number)?|"
    r"(?:cah|oah)?docket(?:number|no\.?)?|number|no\.?|:|#)+"
)


def norm_id(s: str) -> str:
    t = s.lower().replace("’", "'").replace("‐", "-").replace("‑", "-")
    t = re.sub(r"\s+", "", t).strip(".;,")
    prev = None
    while prev != t:
        prev = t
        t = _PREFIX.sub("", t)
    m = re.fullmatch(r"r-?0*(\d+)", t)
    if m and "-" not in t[2:]:
        return f"r{int(m.group(1))}"
    return t


def grade(item: dict, parsed: dict | None) -> str:
    if not isinstance(parsed, dict) or "answer" not in parsed:
        return "FORMAT_ERROR"
    ans = parsed["answer"]
    if ans is None:
        return "ABSTAIN"
    if not isinstance(ans, str):
        return "FORMAT_ERROR"
    if not ans.strip():
        return "ABSTAIN"
    gold = item["gold"]
    kind = gold["kind"]
    golds = [gold["answer"], *gold.get("alt", [])]
    if kind == "date":
        got = parse_date(ans)
        want = {parse_date(g) for g in golds} - {None}
        return "PASS" if got is not None and got in want else "FAIL"
    if kind == "time":
        got_t = parse_time(ans)
        want_t = {parse_time(g) for g in golds} - {None}
        return "PASS" if got_t is not None and got_t in want_t else "FAIL"
    if kind == "id":
        got_i = norm_id(ans)
        return "PASS" if got_i and got_i in {norm_id(g) for g in golds} else "FAIL"
    return "FORMAT_ERROR"
