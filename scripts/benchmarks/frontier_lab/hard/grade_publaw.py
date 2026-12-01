"""Grader for H3_publaw. Congress and law number must match exactly."""

from __future__ import annotations

import re

_PREFIX = r"(?:(?:pub(?:lic)?\.?\s*l(?:aw|\.)?|p\.?\s*l\.?)\s*(?:no\.?\s*)?)?"
_ANSWER = re.compile(rf"^\s*{_PREFIX}(\d{{1,3}})\s*[-‐-―]\s*(\d{{1,4}})\s*\.?\s*$", re.I)


def grade(item: dict, parsed: dict | None) -> str:
    if not isinstance(parsed, dict) or "answer" not in parsed:
        return "FORMAT_ERROR"
    ans = parsed["answer"]
    if ans is None:
        return "ABSTAIN"
    if not isinstance(ans, str):
        return "FORMAT_ERROR"
    m = _ANSWER.match(ans)
    if not m:
        return "FAIL"
    gold = item["gold"]
    if int(m.group(1)) == int(gold["congress"]) and int(m.group(2)) == int(gold["law"]):
        return "PASS"
    return "FAIL"
