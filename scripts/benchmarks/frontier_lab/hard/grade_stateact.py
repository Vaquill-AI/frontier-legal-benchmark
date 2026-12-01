"""Grader for H5_stateact: the session law that amended a state section in a given year.

Year AND chapter must both match, and nothing else may be named. Accepted spellings (WA, MN):
"2011 c 166", "chapter 166, Laws of 2011", "Laws 2011, ch. 166", "Laws of 2011, chapter 166",
"2019 Minnesota Session Laws, chapter 50". Florida: "Laws of Florida, chapter 2023-15",
"Ch. 2023-15, Laws of Fla.", "2023-15". A bill number instead of a chapter, a special-session
act, a wrong year, a wrong chapter, or two different chapters all grade FAIL.

Return values: PASS, FAIL, ABSTAIN (answer is null), FORMAT_ERROR (not an object with a string
or null "answer").
"""

from __future__ import annotations

import re

_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
_CHAP = re.compile(r"(?<![A-Za-z])(?:c|ch|chap|chapter)\b\.?\s*(\d+)(?!\d)", re.I)
_FL = re.compile(r"(?<!\d)((?:19|20)\d{2})\s*-\s*(\d{1,4})(?!\d)")
_SPECIAL = re.compile(r"\bsp\.?\s*s\b|special\s+session|\d+\s*sp\d|\bex\d{4}|extra\s+session|\bsp\s*\d", re.I)


def grade(item: dict, parsed: dict | None) -> str:
    if not isinstance(parsed, dict) or "answer" not in parsed:
        return "FORMAT_ERROR"
    ans = parsed["answer"]
    if ans is None:
        return "ABSTAIN"
    if not isinstance(ans, str):
        return "FORMAT_ERROR"
    gold = item["gold"]
    text = ans.replace("–", "-").replace("—", "-").replace("‑", "-").strip()
    if not text or _SPECIAL.search(text):
        return "FAIL"
    year = int(gold["year"])
    if gold["state"] == "FL":
        want = (year, int(str(gold["chapter"]).split("-")[-1]))
        found = {(int(a), int(b)) for a, b in _FL.findall(text)}
        return "PASS" if found == {want} else "FAIL"
    years = {int(y) for y in _YEAR.findall(text)}
    chaps = {int(c) for c in _CHAP.findall(text)}
    return "PASS" if years == {year} and chaps == {int(gold["chapter"])} else "FAIL"
