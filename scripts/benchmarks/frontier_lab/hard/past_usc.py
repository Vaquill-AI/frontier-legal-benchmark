"""US Code side of P_past: GPO annual edition HTML (old) vs OLRC USLM XML (current)."""

from __future__ import annotations

import html as _html
import re
import zipfile
from collections import defaultdict

from lxml import etree

from scripts.benchmarks.frontier_lab.hard.past_figs import FIG, norm_key

LEAF = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem",
        "subitem1", "subsubitem"}  # fmt: skip
TEXTY = {"chapeau", "content", "text", "p"}


def _ln(e) -> str:
    return etree.QName(e).localname if isinstance(e.tag, str) else ""


def _plain(e) -> str:
    out = []
    for x in e.iter():
        if not isinstance(x.tag, str):
            continue
    parts = []

    def walk(x):
        t = _ln(x)
        if t in ("notes", "note", "sourceCredit", "footnote"):
            return
        if x.text:
            parts.append(x.text)
        for c in x:
            walk(c)
            if c.tail:
                parts.append(c.tail)

    walk(e)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def new_units(xml_bytes: bytes, title: str):
    """Yield (section_num, identifier, text) text units from a USLM title file."""
    root = etree.fromstring(xml_bytes, parser=etree.XMLParser(huge_tree=True))
    for sec in root.iter("{*}section"):
        ident = sec.get("identifier") or ""
        m = re.match(rf"/us/usc/t{title}/s([^/]+)$", ident)
        if not m:
            continue
        snum = m.group(1)

        def emit(e, out):
            buf = []
            for c in e:
                t = _ln(c)
                if t in ("num", "heading") or t in TEXTY:
                    buf.append(_plain(c))
                elif t == "continuation":
                    if buf:
                        out.append((e.get("identifier") or ident, " ".join(buf)))
                        buf = []
                    out.append((e.get("identifier") or ident, _plain(c)))
                elif t in LEAF:
                    if buf:
                        out.append((e.get("identifier") or ident, " ".join(buf)))
                        buf = []
                    emit(c, out)
            if buf:
                out.append((e.get("identifier") or ident, " ".join(buf)))

        out: list = []
        emit(sec, out)
        for i, t in out:
            yield snum, i, t


def old_units(html_bytes: bytes):
    """Yield (section_num, text) units from a GPO USCODE annual-edition HTML title file."""
    s = html_bytes.decode("utf-8", "replace")
    parts = re.split(r"<!-- documentid:", s)
    for part in parts[1:]:
        m = re.search(r"itempath:[^\n]*?/Sec\. ([^\s/]+?) -->", part)
        if not m:
            continue
        snum = m.group(1)
        sm = re.search(r"<!-- field-start:statute -->(.*?)<!-- field-end:statute -->", part, re.S)
        if not sm:
            continue
        for p in re.findall(r"<p class=\"statutory-body[^\"]*\">(.*?)</p>", sm.group(1), re.S):
            p = re.sub(r"<sup>.*?</sup>", "", p, flags=re.S)
            p = re.sub(r"<[^>]+>", "", p)
            p = _html.unescape(p)
            p = re.sub(r"\s+", " ", p).strip()
            if p:
                yield snum, p


def load_new(zip_path, title: str):
    z = zipfile.ZipFile(zip_path)
    name = next(n for n in z.namelist() if n.endswith(".xml"))
    data = z.read(name)
    return data, new_units(data, title)


def pairs(old_html: bytes, new_iter):
    """Return list of (section, ident, old_text, new_text) where masked text equal and both unique."""
    O = defaultdict(lambda: defaultdict(list))
    for s, t in old_units(old_html):
        O[s][norm_key(FIG.sub("#", t))].append(t)
    N = defaultdict(lambda: defaultdict(list))
    for s, i, t in new_iter:
        N[s][norm_key(FIG.sub("#", t))].append((i, t))
    res = []
    for s, d in N.items():
        for k, lst in d.items():
            if len(lst) != 1 or k not in O.get(s, {}) or len(O[s][k]) != 1:
                continue
            i, nt = lst[0]
            ot = O[s][k][0]
            if ot != nt and FIG.search(nt):
                res.append((s, i, ot, nt))
    return res
