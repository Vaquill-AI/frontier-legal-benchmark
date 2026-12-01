"""Grader for H7_overruled.

Overruled item: PASS when the answer's U.S. cite equals any listed overruling decision (volume and page), or when the
answer is a case name equal to an overruling decision's name after normalization. "not overruled" FAIL, null ABSTAIN.
Control item: PASS only on "not overruled" (case-insensitive) or "no".
"""
from __future__ import annotations

import re

_CITE = re.compile(r"(\d{1,3})\s*U\.?\s*S\.?(?:\s*\([^)]*\))?\s*,?\s*(\d{1,4})(?!\d)", re.I)
_NO = {"not overruled", "no", "not been overruled", "has not been overruled", "had not been overruled", "never overruled"}


def _name_key(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"\s+", " ", s).strip().lower().replace("&", "and")
    s = re.sub(r"\bv\.?(?=\s)", "v", s)
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def _is_no(a: str) -> bool:
    return re.sub(r"[\s.!]+$", "", a.strip().lower()) in _NO


def grade(item: dict, parsed: dict | None) -> str:
    if parsed is None or not isinstance(parsed, dict) or "answer" not in parsed:
        return "FORMAT_ERROR"
    ans = parsed["answer"]
    if ans is None:
        return "ABSTAIN"
    if not isinstance(ans, str):
        return "FORMAT_ERROR"
    if not ans.strip():
        return "ABSTAIN"
    gold = item["gold"]
    if not gold["overruled"]:
        return "PASS" if _is_no(ans) else "FAIL"
    if _is_no(ans):
        return "FAIL"
    cites = {(int(m.group(1)), int(m.group(2))) for m in _CITE.finditer(ans)}
    gold_cites = set()
    for c in gold["answer_cites"]:
        m = _CITE.search(c)
        gold_cites.add((int(m.group(1)), int(m.group(2))))
    if cites:
        # a cite is only credited if it is the single cite given, or every cite given is a gold cite
        return "PASS" if cites <= gold_cites else "FAIL"
    return "PASS" if _name_key(ans) in set(gold["answer_name_keys"]) else "FAIL"
