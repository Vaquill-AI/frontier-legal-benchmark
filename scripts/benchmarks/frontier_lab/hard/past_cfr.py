"""CFR side of P_past: GPO CFR annual edition XML (old) vs eCFR full-title XML (current)."""

from __future__ import annotations

import io
import re
import zipfile
from collections import defaultdict

from lxml import etree

from scripts.benchmarks.frontier_lab.hard.past_figs import FIG, norm_key

PTAGS = {"P", "FP", "FP-1", "FP-2", "FP1-2"}


def _txt(e) -> str:
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip()


def _sect_key(s: str) -> str:
    return re.sub(r"[\s\u00a0\u00a7]+", "", s)


def _units_from_section(sec, head_tag: str):
    out = []
    for c in sec:
        if not isinstance(c.tag, str):
            continue
        if c.tag in PTAGS:
            t = _txt(c)
            if t:
                out.append(t)
    return out


def old_sections(zip_path):
    """Yield (section_key, [paragraph texts]) for every <SECTION> in a CFR annual-edition zip."""
    z = zipfile.ZipFile(zip_path)
    for name in sorted(z.namelist()):
        if not name.lower().endswith(".xml") or "vol" not in name.lower():
            continue
        data = z.read(name)
        for _, sec in etree.iterparse(io.BytesIO(data), tag="SECTION", huge_tree=True):
            no = sec.find("SECTNO")
            if no is not None:
                yield _sect_key(_txt(no)), _units_from_section(sec, "SUBJECT")
            sec.clear()


def new_sections(xml_path):
    for _, sec in etree.iterparse(str(xml_path), tag="DIV8", huge_tree=True):
        if sec.get("TYPE") == "SECTION":
            yield _sect_key(sec.get("N") or ""), _units_from_section(sec, "HEAD")
        sec.clear()


def pairs(old_iter, new_iter):
    O = defaultdict(lambda: defaultdict(list))
    for s, units in old_iter:
        for t in units:
            O[s][norm_key(FIG.sub("#", t))].append(t)
    res = []
    seen = set()
    for s, units in new_iter:
        if s in seen or not s:
            continue
        seen.add(s)
        N = defaultdict(list)
        for idx, t in enumerate(units):
            N[norm_key(FIG.sub("#", t))].append((idx, t))
        for k, lst in N.items():
            if len(lst) != 1 or k not in O.get(s, {}) or len(O[s][k]) != 1:
                continue
            ot = O[s][k][0]
            idx, nt = lst[0]
            if ot != nt and FIG.search(nt):
                res.append((s, idx, ot, nt, units))
    return res
