"""Figure tokenizer and figure-only diff shared by the P_past builder (USC and CFR)."""

from __future__ import annotations

import re

from scripts.benchmarks.frontier_lab.hard.grade_past import NUMWORD, parse_figure

_AMT = rf"(?:(?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d+)?|(?:{NUMWORD})(?:[\s\-]+(?:{NUMWORD}|and))*)"
FIG = re.compile(
    rf"\$\s?(?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d+)?(?:\s(?:thousand|million|billion|trillion))?"
    rf"|\b{_AMT}\s?(?:percent|per centum)\b"
    rf"|\b{_AMT}[\s\-](?:calendar[\s\-]|business[\s\-]|consecutive[\s\-])?"
    rf"(?:days?|weeks?|months?|years?|hours?)\b",
    re.I,
)
# a figure that is only a year-style number or tied to a fiscal-year window is never used
_YEARISH = re.compile(r"fiscal year|calendar year \d{4}|taxable years? (?:beginning|ending)", re.I)


def norm_key(masked: str) -> str:
    return re.sub(r"[^a-z0-9#]+", "", masked.lower())


def figure_only_diff(old: str, new: str, max_figs: int = 3):
    """Return (old_figs, new_figs, changed_idx, spans_in_new) if the two texts differ only in
    1..max_figs figure tokens, else None. Unchanged figure tokens must match character for character."""
    fo = list(FIG.finditer(old))
    fn = list(FIG.finditer(new))
    if not fo or len(fo) != len(fn):
        return None
    if FIG.sub("#", old) != FIG.sub("#", new) and norm_key(FIG.sub("#", old)) != norm_key(
        FIG.sub("#", new)
    ):
        return None
    changed = []
    for i, (a, b) in enumerate(zip(fo, fn)):
        if a.group(0) == b.group(0):
            continue
        pa, pb = parse_figure(a.group(0)), parse_figure(b.group(0))
        if pa is None or pb is None or pa == pb:
            return None  # formatting-only or unparseable difference
        changed.append(i)
    if not (1 <= len(changed) <= max_figs):
        return None
    return fo, fn, changed
