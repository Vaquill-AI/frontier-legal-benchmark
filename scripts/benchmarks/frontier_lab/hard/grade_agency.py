"""Grader for H9_agency: one fact from an MSPB decision or an OLC opinion.

gold.type is one of:
  disposition  exact match of one of affirm, reverse, vacate, remand, dismiss (case and
               surrounding whitespace ignored, nothing else accepted)
  date         the same calendar day, ISO, "Month D, YYYY", "D Month YYYY" or M/D/YYYY
  addressee    PASS when the normalized answer equals the normalized gold.answer or any
               normalized string in gold.accept (office-and-title variants recorded per item)
"""

from __future__ import annotations

import datetime as dt
import re

DISPOSITIONS = ("affirm", "reverse", "vacate", "remand", "dismiss")
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"], 1)}
_MON_RX = "(" + "|".join(_MONTHS) + ")"


def parse_date(s: str) -> dt.date | None:
    s = re.sub(r"\s+", " ", s.strip().lower().replace(",", ", ").replace(",  ", ", "))
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    try:
        m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
        if m:
            return dt.date(int(m[1]), int(m[2]), int(m[3]))
        m = re.fullmatch(_MON_RX + r" (\d{1,2}),? (\d{4})", s)
        if m:
            return dt.date(int(m[3]), _MONTHS[m[1]], int(m[2]))
        m = re.fullmatch(r"(\d{1,2}) " + _MON_RX + r",? (\d{4})", s)
        if m:
            return dt.date(int(m[3]), _MONTHS[m[2]], int(m[1]))
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
        if m:
            return dt.date(int(m[3]), int(m[1]), int(m[2]))
    except ValueError:
        return None
    return None


def norm_office(s: str) -> str:
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\bdept\b\.?", "department", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(the|of)\b", " ", s)
    return " ".join(s.split())


def accept_variants(answer: str) -> list[str]:
    """Equivalent office names recorded in gold.accept for an addressee answer."""
    out = {answer}
    parts = [p.strip() for p in answer.split(",")]
    for v in list(out):
        out.add(re.sub(r"^(Acting|Deputy) ", "", v))
    if len(parts) == 2:
        out.add(f"{parts[1]}, {parts[0]}")
        out.add(f"{parts[0]} of the {parts[1]}")
        out.add(f"{parts[0]}, {parts[1]}".replace("Department of", "Dept. of"))
        a = re.sub(r"^(Acting|Deputy) ", "", parts[0])
        out.add(f"{a}, {parts[1]}")
        out.add(f"{a} of the {parts[1]}")
    out.discard(answer)
    return sorted(out)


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
    kind = gold["type"]
    if kind == "disposition":
        a = ans.strip().lower()
        if a not in DISPOSITIONS:
            return "FAIL"
        return "PASS" if a == gold["answer"] else "FAIL"
    if kind == "date":
        d = parse_date(ans)
        if d is None:
            return "FORMAT_ERROR"
        return "PASS" if d.isoformat() == gold["answer"] else "FAIL"
    if kind == "addressee":
        got = norm_office(ans)
        ok = {norm_office(gold["answer"])} | {norm_office(x) for x in gold.get("accept", [])}
        return "PASS" if got in ok else "FAIL"
    raise ValueError(f"unknown gold type {kind}")
