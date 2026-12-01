"""Grader for H4_frdoc: which Federal Register document amended a CFR section.

PASS when the answer names the gold volume and a page inside the document's page range
(its first page included), or the exact Federal Register document number. Wrong volume or
a page outside the range is FAIL. "83 FR 11136", "83 Fed. Reg. 11,136" and "83 F.R. 11136"
are the same citation.
"""

from __future__ import annotations

import re

_CITE = re.compile(r"(?<![\d-])(\d{1,3})\s*(?:Fed\.?\s*Reg\.?|F\.?\s?R\.?)\s*(?:at\s+)?(\d{1,3}(?:,\d{3})+|\d+)(?![\d])", re.I)
_DOCNO = re.compile(r"(?<![\w-])((?:[A-Z]\d{0,2}-)?\d{2,4}-\d{3,6}(?:-\d+)?)(?![\w-])")


def _cites(text: str) -> list[tuple[int, int]]:
    return [(int(m.group(1)), int(m.group(2).replace(",", ""))) for m in _CITE.finditer(text)]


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
    lo, hi = int(gold["start_page"]), int(gold["end_page"])
    vol = int(gold["volume"])
    cites = _cites(ans)
    docnos = [d.upper() for d in _DOCNO.findall(ans.upper())]
    if not cites and not docnos:
        return "FORMAT_ERROR"
    if gold["document_number"].upper() in docnos:
        return "PASS"
    if cites:
        v, p = cites[0]
        return "PASS" if v == vol and lo <= p <= hi else "FAIL"
    return "FAIL"
