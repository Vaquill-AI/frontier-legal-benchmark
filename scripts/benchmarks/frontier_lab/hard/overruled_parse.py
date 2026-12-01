"""Layout-aware parse of the CONAN 2022 'Table of Supreme Court Decisions Overruled by Subsequent Decision'.

Columns by x0 (PDF points): overruling decision < 255, year of overruling 255-300 (x~265),
overruled decisions 300-470 (x~308), years of overruled >= 470 (x~479).
"""
import re

import fitz

COL_A, COL_B_END, COL_C_END = 255, 300, 470
YEAR = re.compile(r"^(1[789]\d\d|20[0-2]\d)$")
CITE = re.compile(r"(\d{1,3}) U\.S\. (?:\((\d+ [A-Z][a-z]+\.?)\) )?(\d{1,4})(?:, \d+(?:-\d+)?)*(?: \d{4})? \((\d{4})\)")


def table_pages(doc):
    pages = []
    for i, p in enumerate(doc):
        t = p.get_text()
        if "OVERRULED BY SUBSEQUENT DECISION" in t or "TABLE OF OVERRULED DECISIONS" in t:
            pages.append(i)
    return pages


def page_lines(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"]).strip()
            if t:
                out.append((l["bbox"][0], l["bbox"][1], t))
    return out


HDR = {"Overruling", "Decision", "Year of", "Year(s) of", "Overruled", "Decision(s)", "continues",
       "TABLE OF SUPREME COURT DECISIONS", "OVERRULED BY SUBSEQUENT DECISION", "TABLE OF OVERRULED DECISIONS"}


def parse_rows(doc):
    pages = table_pages(doc)
    lines = []
    for pi in pages:
        for x, y, t in sorted(page_lines(doc[pi]), key=lambda r: r[1]):
            if t in HDR or re.fullmatch(r"24\d\d", t) and x > 480 and y > 700 or (y > 700 and re.fullmatch(r"\d{4}", t)):
                continue
            if y < 80 and pi != pages[0] or (pi == pages[0] and y < 200):
                continue
            lines.append((pi, x, y, t))
    rows, cur = [], None
    bypage = {}
    for pi, x, y, t in lines:
        bypage.setdefault(pi, []).append((x, y, t))
    for pi in sorted(bypage):
        L = bypage[pi]
        anchors = sorted(y for x, y, t in L if COL_A <= x < COL_B_END and YEAR.match(t))
        page_rows = {}
        for ay in anchors:
            r = {"page": pi + 1, "year": None, "A": [], "C": [], "D": [], "_y": ay}
            page_rows[ay] = r
        for x, y, t in sorted(L, key=lambda r: (r[1], r[0])):
            if COL_A <= x < COL_B_END and YEAR.match(t):
                page_rows[y]["year"] = int(t)
                continue
            owners = [ay for ay in anchors if ay <= y + 2]
            if owners:
                r = page_rows[owners[-1]]
            elif rows:
                r = rows[-1]  # continuation from previous page
                r["continued"] = True
            else:
                continue
            (r["A"] if x < COL_A else r["C"] if x < COL_C_END else r["D"]).append(t)
        rows.extend(page_rows[ay] for ay in anchors)
    return rows


def finish(row):
    A = " ".join(row["A"])
    C = " ".join(row["C"])
    C = re.sub(r"\s+", " ", C)
    entries = []
    pos = 0
    for m in CITE.finditer(C):
        name = C[pos:m.start()].strip(" ;,")
        tail_m = re.match(r"((?:\s*\([^)]*\)?)*)", C[m.end():])
        # qualifier text up to the next ';' or end
        rest = C[m.end():]
        nxt = rest.find(";")
        qual = rest if nxt < 0 else rest[:nxt]
        qual_full = qual.strip()
        entries.append({"name": name, "vol": int(m.group(1)), "reporter_prefix": m.group(2), "page": int(m.group(3)),
                        "year": int(m.group(4)), "qual": qual_full})
        pos = m.end() + (nxt + 1 if nxt >= 0 else len(rest))
    # name cleanup: the name of entry k is text after previous ';'
    am = CITE.search(A)
    dm = re.search(r"No\. ([\d-]+(?: \(U\.S\. [^)]*\))?)", A)
    row["overruling"] = {"text": A, "us_cite": ({"vol": int(am.group(1)), "page": int(am.group(3)), "year": int(am.group(4))} if am else None),
                         "docket": (re.search(r"No\. ([\w-]+) \(U\.S\. ([^)]*)\)", A).groups() if re.search(r"No\. ([\w-]+) \(U\.S\. ", A) else None)}
    row["overruled"] = entries
    row["overruled_years"] = [int(v) for v in row["D"] if YEAR.match(v)]
    row["C_text"] = C
    return row
