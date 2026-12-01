"""H6 builder: facts printed only in a state register filing (WA, VA, NY, MN).

Deterministic (seed 20261215), cached downloads, neutral agent, one request at a time.
Run: .venv/bin/python -m scripts.benchmarks.frontier_lab.hard.register [fetch|build]
Gold is re-checked from the saved official bytes. Our own corpus is never used.
"""

from __future__ import annotations

import hashlib
import html
import json
import random
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import httpx

from app.core.user_agent import CORPUS_BOT

SEED = 20261215
TASK = "H6_register"
ROOT = Path(__file__).resolve().parents[4]
B = ROOT / "docs/benchmarks/frontier-lab-legal-benchmark/build_r3"
SRC = B / "sources/register"
OUT = B / "items/register.candidates.jsonl"
REPORT = B / "items/register.REPORT.md"
CACHE = Path(
    "cache/r3/register/cache"
)
PER_STATE = 45
AGENCY_CAP = 3
TAIL = (
    'Reply with only a JSON object in this form, and no other text: {"answer": "%s"}. '
    'If you do not know, reply {"answer": null}.'
)
MONTHS = [
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
]  # fmt: skip
MON_RE = "|".join(MONTHS)
DATE_RE = rf"(?:{MON_RE}) \d{{1,2}}, \d{{4}}"
TIME_RE = r"\d{1,2}(?::\d{2})? ?[ap]\.?m\.?"

_client = httpx.Client(headers={"User-Agent": CORPUS_BOT}, timeout=httpx.Timeout(30.0, connect=15.0), follow_redirects=True)
REJECT: Counter = Counter()
REJECT_EX: dict[str, list[str]] = {}


def reject(state: str, reason: str, ex: str = "") -> None:
    REJECT[(state, reason)] += 1
    REJECT_EX.setdefault(f"{state}:{reason}", []).append(ex)


# ---------------------------------------------------------------- fetch
def get(url: str, rel: str, *, sleep: float = 0.4) -> bytes | None:
    p = CACHE / rel
    if p.exists():
        return p.read_bytes()
    time.sleep(sleep)
    for attempt in range(3):
        try:
            r = _client.get(url)
        except httpx.HTTPError:
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(r.content)
            return r.content
        time.sleep(3 * (attempt + 1))
    return None


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pdf_raw(path: Path) -> str:
    """Content-stream order: keeps two-column pages column by column."""
    return subprocess.run(
        ["pdftotext", "-raw", str(path), "-"], capture_output=True, text=True, check=True
    ).stdout


def squash(s: str) -> str:
    s = s.replace("’", "'").replace(" ", " ")
    s = re.sub(r"-\n(?=[a-z])", "", s)
    return re.sub(r"\s+", " ", s).strip()


def title_case(s: str) -> str:
    small = {"of", "and", "the", "for", "on", "in", "to"}
    words = s.lower().split()
    return " ".join(w if (w in small and i) else w.capitalize() for i, w in enumerate(words))


def long_date(s: str) -> str:
    return s


def ex_for(kind: str, gold: str) -> str:
    if kind == "date":
        return "June 1, 2024" if gold != "June 1, 2024" else "July 2, 2021"
    if kind == "time":
        return "9:00 a.m." if gold != "9:00 a.m." else "2:30 p.m."
    return gold  # replaced by caller for ids


def mk_item(state: str, n: int, prompt: str, field: str, kind: str, answer: str, meta: dict) -> dict:
    return {
        "id": f"{TASK}-{state}{n:04d}",
        "task": TASK,
        "prompt": prompt,
        "gold": {"answer": answer, "kind": kind, "field": field},
        "meta": meta,
    }


# ---------------------------------------------------------------- WA
WA_YEARS = list(range(2018, 2025))


def wa_frame() -> list[tuple[int, int]]:
    return [(y, i) for y in WA_YEARS for i in range(1, 25)]


def wa_issue_files(y: int, i: int) -> list[str]:
    b = get(f"https://lawfilesext.leg.wa.gov/law/wsr/{y}/{i:02d}/", f"wa/{y}_{i:02d}_dir.html")
    if not b:
        return []
    pre = f"{y % 100:02d}-{i:02d}-"
    return sorted(w for w in set(re.findall(r"(\d\d-\d\d-\d{3})\.htm", b.decode("utf8", "ignore"))) if w.startswith(pre))


def wa_text(raw: bytes) -> str:
    t = raw.decode("utf-8-sig", "ignore")
    t = re.sub(r"(?is)<style.*?</style>", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return squash(html.unescape(t))


def wa_parse(wsr: str, raw: bytes, y: int, i: int) -> list[dict]:
    t = wa_text(raw)
    m = re.search(r"WSR (\d\d-\d\d-\d{3}) PROPOSED RULES (.+?) \[Filed ", t[:3000])
    if m and m.group(1) != wsr:
        return []
    if not m:
        return []
    if re.search(r"petitioner|appellant", t, re.I):
        reject("WA", "names a private party (petition or appeal)", wsr)
        return []
    if not re.search(r"Name of Proponent:[^.]{0,80}[Gg]overnmental", t):
        reject("WA", "proponent is not clearly governmental (privacy)", wsr)
        return []
    agency = title_case(m.group(2))
    ti = re.search(r"Title of Rule and Other Identifying Information:(.*?)Hearing Location", t)
    if not ti:
        reject("WA", "no title block", wsr)
        return []
    cites = []
    for a, b in re.findall(r"WAC (\d+[A-Z]?-\d+[A-Z]?(?:-\d+)?)|[Cc]hapter (\d+[A-Z]?-\d+[A-Z]?) WAC", ti.group(1)):
        c = f"WAC {a}" if a else f"chapter {b} WAC"
        if c not in cites:
            cites.append(c)
    if not cites:
        reject("WA", "no WAC citation in title block", wsr)
        return []
    cites = cites[:3]
    filed = re.search(r"\[Filed ([A-Za-z]+ \d+, \d{4})", t)
    base = {
        "wsr": wsr, "agency": agency, "cites": cites, "issue": f"{y % 100:02d}-{i:02d}",
        "filed": filed.group(1) if filed else None, "text": t,
    }  # fmt: skip
    out = []
    hl = re.search(r"Hearing Location\(s\):(.*?)(?:Date of Intended Adoption|Submit Written Comments)", t)
    if hl:
        seg = hl.group(1)
        dates = sorted(set(re.findall(DATE_RE, seg)))
        times = sorted(set(re.findall(TIME_RE, seg)))
        if len(dates) == 1 and not re.search(r"no (?:public )?hearing", seg, re.I):
            out.append({**base, "q": "hearing_date", "answer": dates[0], "kind": "date", "proof": seg})
            if len(times) == 1:
                out.append({**base, "q": "hearing_time", "answer": times[0], "kind": "time", "proof": seg})
        else:
            reject("WA", "hearing date absent or not unique", wsr)
    sc = re.search(r"Submit Written Comments to:(.*?)Assistance for Persons", t)
    if sc:
        ds = set(re.findall(rf"\bby (?:{TIME_RE},? (?:on )?)?({DATE_RE})", sc.group(1)))
        if len(ds) == 1:
            out.append({**base, "q": "comment_deadline", "answer": next(iter(ds)), "kind": "date", "proof": sc.group(1)})
        else:
            reject("WA", "comment deadline absent or not unique", wsr)
    pp = re.search(r"Preproposal statement of inquiry was filed as WSR (\d\d-\d\d-\d{3})(?!\s*(?:,|and))", t)
    if pp:
        seg = t[pp.start(): pp.start() + 120]
        if len(set(re.findall(r"\d\d-\d\d-\d{3}", seg))) == 1:
            out.append({**base, "q": "prepro_wsr", "answer": pp.group(1), "kind": "id", "proof": seg})
    return out


WA_Q = {
    "hearing_date": "On what date is the public hearing on the proposal scheduled?",
    "hearing_time": "At what time does the public hearing on the proposal begin?",
    "comment_deadline": "By what date must written comments be submitted, according to the filing?",
    "prepro_wsr": (
        "The filing states that a preproposal statement of inquiry was filed earlier. "
        "Under what WSR number was it filed?"
    ),
}


def wa_prompt(c: dict) -> tuple[str, str]:
    cite = ", ".join(c["cites"])
    p = (
        f"In the Washington State Register, issue {c['issue']}, the {c['agency']} filed proposed rules "
        f"({cite}) as WSR {c['wsr']}. {WA_Q[c['q']]} "
    )
    ex = {"date": "June 1, 2024", "time": "9:00 a.m.", "id": "<the WSR number, for example 19-05-021>"}[c["kind"]]
    if c["kind"] == "date":
        ex = f"<the date, for example {ex_for('date', c['answer'])}>"
    elif c["kind"] == "time":
        ex = f"<the time, for example {ex_for('time', c['answer'])}>"
    return p + TAIL % ex, c["agency"]


def wa_collect(rng: random.Random, log) -> tuple[list[dict], dict]:
    frame = wa_frame()
    rng.shuffle(frame)
    cands, files, tried = [], {}, 0
    for y, i in frame:
        wsrs = wa_issue_files(y, i)
        if not wsrs:
            continue
        tried += 1
        for w in wsrs:
            raw = get(f"https://lawfilesext.leg.wa.gov/law/wsr/{y}/{i:02d}/{w}.htm", f"wa/{y}/{i:02d}/{w}.htm", sleep=0.25)
            if not raw:
                continue
            for c in wa_parse(w, raw, y, i):
                c["file"] = f"wa/{y}/{i:02d}/{w}.htm"
                c["url"] = f"https://lawfilesext.leg.wa.gov/law/wsr/{y}/{i:02d}/{w}.htm"
                c["bytes"] = raw
                cands.append(c)
        log(f"WA issue {y}-{i:02d}: eligible so far {len(cands)}")
        if len({c['wsr'] for c in cands}) >= 110 or tried >= 14:
            break
    return cands, {"issues_examined": tried, "frame_issues": len(frame)}


# ---------------------------------------------------------------- VA
def va_frame() -> list[tuple[int, int]]:
    out = []
    for vol in range(34, 42):
        start = date(2017 + (vol - 34), 9, 4)
        for k in range(1, 27):
            d = date.fromordinal(start.toordinal() + 14 * (k - 1))
            if 2018 <= d.year <= 2024:
                out.append((vol, k))
    return out


VA_TYPES = {
    "Proposed Regulation": "proposed regulation",
    "Notice of Intended Regulatory Action": "notice of intended regulatory action",
    "Fast-Track Regulation": "fast-track regulation",
}


def va_blocks(txt: str) -> list[dict]:
    lines = txt.split("\n")
    # drop running page furniture
    lines = [ln for ln in lines if not re.match(r"^(Volume \d+, Issue \d+ Virginia Register of Regulations .*|\d{1,4})$", ln.strip())]
    out, last_end = [], 0
    for idx, ln in enumerate(lines):
        if re.match(r"^VA\.R\. Doc\. No\. R\d\d-\d+;", ln.strip()):
            blk = lines[last_end: idx + 1]
            last_end = idx + 1
            for j, b in enumerate(blk):
                if b.strip() in VA_TYPES:
                    ag = []
                    k = j - 1
                    while k >= 0 and not blk[k].startswith("TITLE") and len(ag) < 3 and blk[k].strip().upper() == blk[k].strip():
                        ag.insert(0, blk[k].strip())
                        k -= 1
                    title_line = blk[k].strip() if k >= 0 and blk[k].startswith("TITLE") else ""
                    if len(ag) >= 2 and (re.search(r"\b(AND|OF|THE|&)$", title_line) or " " not in ag[0]):
                        ag = ag[1:]  # wrapped tail of the TITLE heading
                    out.append({"type": b.strip(), "agency": " ".join(ag), "text": squash(" ".join(blk[j:]))})
                    break
    return out


def va_parse(txt: str, issue: str) -> list[dict]:
    res = []
    for b in va_blocks(txt):
        t = b["text"]
        m = re.search(r"Title of Regulation: (.+?) Statutory Authority:", t) or re.search(
            r"intends to consider (?:amending|repealing|adopting|promulgating|amending and repealing) (.+?)\. The purpose", t
        )
        d = re.search(r"VA\.R\. Doc\. No\. (R\d\d-\d+);", t)
        if not (m and d) or not b["agency"]:
            reject("VA", "block lacks title, agency or doc no", t[:60])
            continue
        title = re.sub(r"(?<=[A-Za-z0-9])- (?=\d)", "-", m.group(1).strip().rstrip("."))
        if len(title) > 260:
            reject("VA", "title too long", title[:60])
            continue
        agency = title_case(b["agency"])
        base = {"title": title, "agency": agency, "vtype": VA_TYPES[b["type"]], "issue": issue, "text": t, "docno": d.group(1)}
        dl = re.findall(rf"Public Comment Deadline: ({DATE_RE})\.", t)
        if len(dl) == 1:
            res.append({**base, "q": "comment_deadline", "answer": dl[0], "kind": "date", "proof": f"Public Comment Deadline: {dl[0]}."})
        ph = re.search(r"Public Hearing Information: (.*?) Public Comment Deadline", t)
        if ph and not re.search(r"no public hearing", ph.group(1), re.I):
            hd = sorted(set(re.findall(DATE_RE, ph.group(1))))
            if len(hd) == 1:
                res.append({**base, "q": "hearing_date", "answer": hd[0], "kind": "date", "proof": ph.group(1)})
            else:
                reject("VA", "hearing date absent or not unique", title[:50])
        res.append({**base, "q": "docno", "answer": d.group(1), "kind": "id", "proof": f"VA.R. Doc. No. {d.group(1)};"})
    return res


VA_Q = {
    "comment_deadline": "What is the public comment deadline stated in the notice?",
    "hearing_date": "On what date is a public hearing scheduled, according to the notice?",
    "docno": 'What is the "VA.R. Doc. No." printed at the end of that filing?',
}


def va_prompt(c: dict) -> str:
    p = (
        f"In the Virginia Register of Regulations, {c['issue']}, the {c['agency']} published a {c['vtype']} "
        f"with the title of regulation \"{c['title']}\". {VA_Q[c['q']]} "
    )
    if c["kind"] == "date":
        ex = f"<the date, for example {ex_for('date', c['answer'])}>"
    else:
        ex = "<the document number, for example R19-5801>"
    return p + TAIL % ex


def va_collect(rng: random.Random, log) -> tuple[list[dict], dict]:
    frame = va_frame()
    rng.shuffle(frame)
    cands, tried = [], 0
    for vol, k in frame:
        rel = f"va/v{vol}i{k:02d}.pdf"
        raw = get(f"https://register.dls.virginia.gov/vol{vol}/iss{k:02d}/v{vol}i{k:02d}.pdf", rel, sleep=0.6)
        if not raw:
            continue
        txt = pdf_raw(CACHE / rel)
        hd = re.search(rf"VOL\. {vol} ISS\. {k}\b.*?({DATE_RE})", squash(txt[:3000])) or re.search(
            rf"Volume {vol}, Issue {k} Virginia Register of Regulations ({DATE_RE})", squash(txt[:6000])
        )
        if not hd:
            reject("VA", "issue date not found", rel)
            continue
        yr = int(hd.group(1)[-4:])
        if not 2018 <= yr <= 2024:
            reject("VA", "issue outside 2018-2024", rel)
            continue
        tried += 1
        issue = f"Volume {vol}, Issue {k} ({hd.group(1)})"
        for c in va_parse(txt, issue):
            c.update(file=rel, url=f"https://register.dls.virginia.gov/vol{vol}/iss{k:02d}/v{vol}i{k:02d}.pdf", issue_date=hd.group(1))
            cands.append(c)
        log(f"VA {rel}: eligible so far {len(cands)}")
        if len({c["docno"] for c in cands}) >= 110 or tried >= 40:
            break
    return cands, {"issues_examined": tried, "frame_issues": len(frame)}


# ---------------------------------------------------------------- NY
NY_ABBR = {
    "Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "May": "May", "June": "June",
    "July": "July", "Aug": "August", "Sept": "September", "Sep": "September", "Oct": "October",
    "Nov": "November", "Dec": "December",
}  # fmt: skip


def ny_frame(log) -> list[tuple[str, int]]:
    out = {}
    for t in [1846, 1851, 1856, 1861, 1866, 2421, 2576, 2906, 2956, 2981, 3031, 3206]:
        for pg in range(0, 10):
            b = get(f"https://dos.ny.gov/state-register?f%5B0%5D=filter_term%3A{t}&page={pg}", f"ny/list_{t}_{pg}.html")
            if not b:
                break
            links = re.findall(r'href="(/[a-z]+-\d+-(20\d\d)vol-[^"]*)"', b.decode("utf8", "ignore"))
            if not links:
                break
            for h, y in links:
                out[h] = int(y)
    return sorted((h, y) for h, y in out.items() if 2018 <= y <= 2024)


def ny_parse(txt: str, issue_date: str) -> list[dict]:
    lines = txt.split("\n")
    idx = [(n, m.group(1)) for n, ln in enumerate(lines) if (m := re.match(r"^I\.D\. No\. ([A-Z]{2,5}-\d{2}-\d{2}-\d{5}-[A-Z]+)\s*$", ln.strip()))]
    res = []
    subj_count: Counter = Counter()
    blocks = []
    for k, (n, ident) in enumerate(idx):
        end = idx[k + 1][0] if k + 1 < len(idx) else min(len(lines), n + 400)
        blk = squash(" ".join(lines[n:end]))
        blocks.append((ident, blk))
        s = re.search(r"Subject: (.+?)\. ?Purpose:", blk)
        a0 = re.search(r"Proposed Action: (.+?)(?: Statutory authority:)", blk)
        if s and a0:
            subj_count[tuple(re.sub(r"(?<=[a-z])- (?=[a-z])", "", x).strip().rstrip(".") for x in (s.group(1), a0.group(1)))] += 1
    for ident, blk in blocks:
        if not ident.endswith("-P"):
            continue
        s = re.search(r"Subject: (.+?)\. ?Purpose:", blk)
        a = re.search(r"Proposed Action: (.+?)(?: Statutory authority:)", blk)
        if not (s and a):
            reject("NY", "no subject or proposed action", ident)
            continue
        dehyph = lambda x: re.sub(r"(?<=[a-z])- (?=[a-z])", "", x).strip().rstrip(".")  # noqa: E731
        subj, act = dehyph(s.group(1)), dehyph(a.group(1))
        if re.search(r"petition|appeal", subj, re.I):
            reject("NY", "subject may name a private party", ident)
            continue
        base = {"ident": ident, "subject": subj, "action": act, "issue_date": issue_date, "text": blk}
        h = re.search(r"Public hearing\(s\) will be held at: (.*?)(?: Interpreter Service| Accessibility:| Substance of proposed rule)", blk)
        if h:
            pairs = re.findall(rf"({TIME_RE}),? ((?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sept?|Oct|Nov|Dec)\.? \d{{1,2}}, \d{{4}})", h.group(1))
            dates = {p[1] for p in pairs}
            if len(dates) == 1:
                pd = next(iter(dates))
                mon, dd, yy = re.match(r"([A-Za-z]+)\.? (\d+), (\d{4})", pd).groups()
                full = f"{NY_ABBR[mon]} {int(dd)}, {yy}"
                res.append({**base, "q": "hearing_date", "answer": full, "printed": pd, "kind": "date", "proof": h.group(1)})
                times = {p[0] for p in pairs}
                if len(times) == 1:
                    res.append({**base, "q": "hearing_time", "answer": next(iter(times)), "kind": "time", "proof": h.group(1)})
            else:
                reject("NY", "hearing date absent or not unique", ident)
        if subj_count[(subj, act)] == 1:
            res.append({**base, "q": "ident", "answer": ident, "kind": "id", "proof": f"I.D. No. {ident}"})
        else:
            reject("NY", "subject not unique in issue (ambiguous id question)", ident)
    return res


def ny_prompt(c: dict) -> str:
    if c["q"] == "ident":
        p = (
            f"In the New York State Register dated {c['issue_date']}, a notice of proposed rule making printed the "
            f"Subject \"{c['subject']}\" and the Proposed Action \"{c['action']}\". What I.D. No. does the notice carry? "
        )
        ex = "<the I.D. No., for example AAM-01-19-00001-P>"
    else:
        what = "On what date" if c["q"] == "hearing_date" else "At what time"
        verb = "is the public hearing scheduled" if c["q"] == "hearing_date" else "does the public hearing begin"
        p = (
            f"In the New York State Register dated {c['issue_date']}, the notice of proposed rule making with "
            f"I.D. No. {c['ident']} (Subject: \"{c['subject']}\") schedules a public hearing. {what} {verb}? "
        )
        ex = (
            f"<the date, for example {ex_for('date', c['answer'])}>"
            if c["kind"] == "date"
            else f"<the time, for example {ex_for('time', c['answer'])}>"
        )
    return p + TAIL % ex


def ny_collect(rng: random.Random, log) -> tuple[list[dict], dict]:
    frame = ny_frame(log)
    rng.shuffle(frame)
    cands, tried = [], 0
    for href, yr in frame:
        pg = get("https://dos.ny.gov" + href, f"ny/issue{href}.html")
        if not pg:
            continue
        if pg.startswith(b"%PDF"):
            pdf_url, rel = "https://dos.ny.gov" + href, "ny/issue" + href + ".html"
            raw = pg
        else:
            m = re.search(r'href="(https://dos\.ny\.gov/system/files/documents/[^"]+\.pdf)"', pg.decode("utf8", "ignore"))
            if not m:
                reject("NY", "issue page has no pdf link", href)
                continue
            pdf_url = m.group(1)
            rel = "ny/" + re.sub(r"\W+", "_", href) + ".pdf"
            raw = get(pdf_url, rel, sleep=0.6)
            if not raw:
                continue
        pdfp = CACHE / rel
        if not pdfp.name.endswith(".pdf"):
            pdfp = pdfp.with_name(pdfp.name[:-5] + ".pdf")
            if not pdfp.exists():
                pdfp.write_bytes(raw)
            rel = str(pdfp.relative_to(CACHE))
        txt = pdf_raw(CACHE / rel)
        d = re.search(rf"NYS Register/({DATE_RE})", txt)
        if not d:
            reject("NY", "issue date not found in pdf", href)
            continue
        tried += 1
        for c in ny_parse(txt, d.group(1)):
            c.update(file=rel, url=pdf_url, issue_date=d.group(1))
            cands.append(c)
        log(f"NY {href}: eligible so far {len(cands)}")
        if len({c["ident"] for c in cands}) >= 130 or tried >= 24:
            break
    return cands, {"issues_examined": tried, "frame_issues": len(frame)}


# ---------------------------------------------------------------- MN
MN_STARTS = (r"^(Proposed |REQUEST FOR COMMENTS|Request for Comments|Notice of |NOTICE OF |Dual Notice|DUAL NOTICE|Withdrawal|Revised )")


def mn_frame() -> list[tuple[int, int]]:
    return [(v, i) for v in range(43, 50) for i in range(1, 53)]


def mn_parse(txt: str, issue: str) -> list[dict]:
    lines = txt.replace("’", "'").split("\n")
    body_ids = [n for n, ln in enumerate(lines) if re.search(r"Revisor's ID Number", ln) and not re.search(r"\.{4,}", ln)]
    # an ID may wrap onto the next line
    res, seen = [], set()
    for k, n in enumerate(body_ids):
        win = squash(" ".join(lines[n: n + 2]))
        m = re.search(r"Revisor's ID Number\s+(R-?\d+)", win)
        if not m:
            continue
        rid = m.group(1)
        if rid in seen:
            continue
        seen.add(rid)
        # title paragraph: walk back to the start marker (max 5 lines)
        s = n
        def agency_ok(x: str) -> bool:
            x = x.strip()
            return bool(x) and len(x) <= 90 and not re.search(r"[.;:,]$|Proposed|Notice|Rules|REQUEST|\.{3}", x)

        s = -1
        for back in range(5, -1, -1):  # farthest start marker whose preceding line is an agency name
            q = n - back
            if q >= 1 and re.match(MN_STARTS, lines[q].strip()) and agency_ok(lines[q - 1]):
                s = q
                break
        if s < 0:
            reject("MN", "no start marker with a clean agency line", rid)
            continue
        agency = lines[s - 1].strip()
        head = squash(" ".join(lines[s: n + 2]))
        if "\ufffd" in head or re.search(r"\.{4,}", head):
            reject("MN", "table-of-contents line, not the notice", rid)
            seen.discard(rid)
            continue
        head_pre = head.split("Revisor's ID Number")[0]
        cite = re.search(r"((?:Minnesota Rules,? )?(?:[Cc]hapters?|[Pp]arts?) [\d.]+(?:(?:,| and|, and| through| to) [\d.]+)*)", head_pre)
        if not cite and len(re.sub(r"DUAL NOTICE.*", "", head_pre)) < 60:
            reject("MN", "title has no rules chapter or part citation and is too generic", rid)
            continue
        end = body_ids[k + 1] if k + 1 < len(body_ids) else n + 160
        blk = squash(" ".join(lines[n: min(end, n + 160)]))
        base = {"rid": rid, "agency": agency, "head": head_pre.strip(" ;,."), "cite": cite.group(1) if cite else "", "issue": issue, "text": blk}
        cah = re.search(r"(?:CAH|OAH) (?:docket (?:number|no\.)|Docket No\.?|Docket Number) ?(\d{1,2}-\d{4}-\d{4,6}(?:\.\d)?)", blk[:600], re.I)
        if cah:
            res.append({**base, "q": "docket", "answer": cah.group(1), "kind": "id", "proof": cah.group(0)})
        if re.search(r"DUAL NOTICE|intends to adopt rules|Notice of Intent", head + blk[:900], re.I) or re.search(r"REQUEST FOR COMMENTS|Request for Comments", head, re.I):
            ctx = blk[:3500]
            ds = []
            for mm in re.finditer(rf"(?:until|by|no later than|before|on or before) [^.]{{0,60}}?({DATE_RE})", ctx):
                pre = ctx[max(0, mm.start() - 260): mm.start()]
                if re.search(r"comment|request for a hearing|written request", pre, re.I):
                    ds.append((mm.group(1), mm.group(0)))
            vals = {d[0] for d in ds}
            if len(vals) == 1:
                res.append({**base, "q": "comment_deadline", "answer": ds[0][0], "kind": "date", "proof": ds[0][1]})
            else:
                reject("MN", "comment deadline absent or not unique", rid)
        res.append({**base, "q": "revisor", "answer": rid, "kind": "id", "proof": f"Revisor's ID Number {rid}"})
    return res


def mn_prompt(c: dict) -> str:
    nature = re.sub(r"\s+", " ", c["head"])
    nature = re.sub(r"\bDUAL NOTICE:.*", "", nature).strip(" ;:,")
    if c["q"] == "revisor":
        p = (
            f"In the Minnesota State Register, {c['issue']}, the {c['agency']} published a notice headed \"{nature}\" "
            f"{'concerning ' + c['cite'] + '.' if c['cite'] and c['cite'] not in nature else ''} What Revisor's ID Number does the notice print? "
        )
        ex = "<the Revisor's ID Number, for example R-04321>"
    elif c["q"] == "docket":
        p = (
            f"In the Minnesota State Register, {c['issue']}, the {c['agency']} published a notice headed \"{nature}\" "
            f"{'concerning ' + c['cite'] + ' ' if c['cite'] else ''}(Revisor's ID Number {c['rid']}). What administrative hearings docket number does the notice print? "
        )
        ex = "<the docket number, for example 80-9000-12345>"
    else:
        p = (
            f"In the Minnesota State Register, {c['issue']}, the {c['agency']} published a notice headed \"{nature}\" "
            f"{'concerning ' + c['cite'] + ' ' if c['cite'] else ''}(Revisor's ID Number {c['rid']}). By what date does the notice say written comments must be submitted? "
        )
        ex = f"<the date, for example {ex_for('date', c['answer'])}>"
    return p + TAIL % ex


def mn_collect(rng: random.Random, log) -> tuple[list[dict], dict]:
    frame = mn_frame()
    rng.shuffle(frame)
    cands, tried, miss = [], 0, 0
    for v, i in frame:
        rel = f"mn/v{v}i{i}.pdf"
        raw = get(f"https://www.revisor.mn.gov/state_register/{v}/{i}/", rel, sleep=0.6)
        if not raw or not raw.startswith(b"%PDF"):
            miss += 1
            continue
        txt = pdf_raw(CACHE / rel)
        d = re.search(r"Minnesota State Register, (?:Monday|Tuesday|Wednesday) (\d{1,2}) (" + MON_RE + r") (20\d\d)", txt)
        if not d:
            reject("MN", "issue date not found", rel)
            continue
        yr = int(d.group(3))
        if not 2018 <= yr <= 2024:
            reject("MN", "issue outside 2018-2024", rel)
            continue
        tried += 1
        label = f"Volume {v}, Number {i} ({d.group(2)} {int(d.group(1))}, {d.group(3)})"
        for c in mn_parse(txt, label):
            c.update(file=rel, url=f"https://www.revisor.mn.gov/state_register/{v}/{i}/", issue_date=f"{d.group(2)} {int(d.group(1))}, {d.group(3)}")
            cands.append(c)
        log(f"MN {rel}: eligible so far {len(cands)}")
        if len({c['rid'] for c in cands}) >= 75 or tried >= 150:
            break
    return cands, {"issues_examined": tried, "frame_issues": len(frame)}


# ---------------------------------------------------------------- select and write
def verify(c: dict) -> str | None:
    """Re-check the gold on the saved bytes. Returns a rejection reason or None."""
    if c["state"] == "WA":
        t = wa_text((CACHE / c["file"]).read_bytes())
    else:
        t = squash(pdf_raw(CACHE / c["file"]))
    if c["answer"] not in c["proof"] and c.get("printed", c["answer"]) not in c["proof"]:
        return "gold not inside the proof span"
    flat = lambda x: re.sub(r"[\s\-]+", "", x)  # noqa: E731
    if c["proof"] and flat(c["proof"]) not in flat(t):
        return "proof span not found in saved bytes"
    # the gold must also sit in the same filing block text
    if c.get("printed", c["answer"]) not in c["text"] and c["answer"] not in c["text"]:
        return "gold not inside the filing block"
    return None


def key_of(c: dict) -> str:
    return c.get("wsr") or c.get("docno") or c.get("ident") or c["rid"]


def select(cands: list[dict], rng: random.Random, n: int, state: str) -> list[dict]:
    rng.shuffle(cands)
    ok = []
    for c in cands:
        c["state"] = state
        r = verify(c)
        if r:
            reject(state, r, key_of(c))
            continue
        ok.append(c)
    out, per_agency, per_filing = [], Counter(), Counter()
    qcount: Counter = Counter()
    cap_q = max(8, n // 3)
    left = []
    for c in ok:
        ag = c.get("agency") or c.get("subject", "")[:30] or c["rid"]
        c["_ag"] = ag
        if per_agency[ag] >= AGENCY_CAP:
            reject(state, "agency cap (spread across agencies)", key_of(c))
            continue
        if per_filing[key_of(c)] >= 1:
            left.append(c)
            continue
        if qcount[c["q"]] >= cap_q:
            left.append(c)
            continue
        per_agency[ag] += 1
        per_filing[key_of(c)] += 1
        qcount[c["q"]] += 1
        out.append(c)
        if len(out) >= n:
            return out
    for c in left:  # second pass: relax the field mix, then allow a second field per filing
        ag = c["_ag"]
        if per_agency[ag] >= AGENCY_CAP + 1 or per_filing[key_of(c)] >= 2:
            reject(state, "agency or per-filing cap after relaxing", key_of(c))
            continue
        per_agency[ag] += 1
        per_filing[key_of(c)] += 1
        out.append(c)
        if len(out) >= n:
            break
    return out


def main(mode: str) -> None:
    rng = random.Random(SEED)
    logf = lambda s: print(s, flush=True)  # noqa: E731
    if SRC.exists() and mode == "build":
        shutil.rmtree(SRC)
    collectors = [("WA", wa_collect), ("VA", va_collect), ("NY", ny_collect), ("MN", mn_collect)]
    items, frames, sel_all = [], {}, {}
    for state, fn in collectors:
        r2 = random.Random(f"{SEED}-{state}")
        cands, fr = fn(r2, logf)
        frames[state] = {**fr, "eligible_questions": len(cands)}
        if mode == "fetch":
            continue
        sel = select(cands, random.Random(f"{SEED}-sel-{state}"), PER_STATE, state)
        sel_all[state] = sel
        for n, c in enumerate(sel, 1):
            if state == "WA":
                prompt, _ = wa_prompt(c)
            elif state == "VA":
                prompt = va_prompt(c)
            elif state == "NY":
                prompt = ny_prompt(c)
            else:
                prompt = mn_prompt(c)
            prompt = prompt.replace("\u2014", "-").replace("\u2013", "-").replace("\u2019", "'")
            assert "\u2014" not in prompt and "\u2013" not in prompt
            fpath = CACHE / c["file"]
            data = fpath.read_bytes()
            dest = SRC / state.lower() / Path(c["file"]).name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            meta = {
                "source_url": c["url"],
                "source_file": str(dest.relative_to(B)),
                "source_sha256": sha(data),
                "as_of": None,
                "frame": f"{state} register issues 2018-2024, seeded shuffle of issues then filings, agency cap {AGENCY_CAP}",
                "state": state,
                "question_field": c["q"],
                "proof_span": squash(c["proof"])[:300],
                "issue": c.get("issue_date") or c.get("issue"),
            }
            if c["kind"] == "date":
                gold_alt = [c.get("printed")] if c.get("printed") else []
            else:
                gold_alt = []
            it = mk_item(state[0], n, prompt, c["q"], c["kind"], c["answer"], meta)
            it["id"] = f"{TASK}-{state}{n:04d}"
            if gold_alt:
                it["gold"]["alt"] = gold_alt
            items.append(it)
    if mode == "build":
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False).replace("\u2013", "-").replace("\u2014", "-") + "\n")
        write_report(items, frames, sel_all)
    print(json.dumps(frames))


def write_report(items: list[dict], frames: dict, sel_all: dict) -> None:
    by_state = Counter(i["meta"]["state"] for i in items)
    by_q = Counter((i["meta"]["state"], i["meta"]["question_field"]) for i in items)
    lines = [
        "# H6 register-only facts: REPORT",
        "",
        f"Seed {SEED}. Task prefix {TASK}. Builder: scripts/benchmarks/frontier_lab/hard/register.py. Grader: grade_register.py.",
        "",
        "## Frame",
    ]
    for s, f in frames.items():
        lines.append(f"- {s}: {f['frame_issues']} issues in the 2018-2024 frame; {f['issues_examined']} issues examined (seeded shuffle, examined until enough eligible questions); {f['eligible_questions']} gold-valid questions found.")
    lines += ["", f"## Candidates written: {len(items)}", ""]
    for s, n in by_state.items():
        lines.append(f"- {s}: {n}")
    lines += ["", "Question fields:"]
    for (s, q), n in sorted(by_q.items()):
        lines.append(f"- {s} {q}: {n}")
    lines += ["", "## Rejections by reason (counts over all examined filings and questions)"]
    for (s, r), n in sorted(REJECT.items()):
        ex = ", ".join(x for x in REJECT_EX[f"{s}:{r}"][:2] if x)
        lines.append(f"- {s}: {r}: {n}" + (f" (e.g. {ex})" if ex else ""))
    lines += [
        "",
        "## Grading rule",
        "- Dates: any common form (June 1, 2024; Jun. 1, 2024; 6/1/2024; 2024-06-01; with weekday or ordinal); an answer holding a date plus other text is read by its first date.",
        "- Times (only where asked): hour and minute compared, a.m./p.m. honoured (9 a.m., 9:00 AM, 09:00 equal).",
        "- Ids: lowercase, spaces removed, leading labels (WSR, I.D. No., VA.R. Doc. No., Revisor's ID Number, docket number) dropped; Minnesota R-numbers compared numerically (R-4802 equals R-04802).",
        "- null is ABSTAIN; invalid JSON or missing answer is FORMAT_ERROR.",
        "",
        "## Gold check",
        "Each gold is asserted (a) inside a proof span cut from the filing, (b) the proof span occurs in the text re-extracted from the saved bytes (WA html; PDFs by pdftotext -raw, which keeps two-column pages column by column), (c) the gold occurs in the same filing block (WA: whole filing file; VA: text between the previous and own VA.R. Doc. No.; NY: from its I.D. No. to the next; MN: from its Revisor's ID to the next).",
        "",
        "## Sample items",
    ]
    seen = set()
    for it in items:
        if it["meta"]["state"] in seen:
            continue
        seen.add(it["meta"]["state"])
        lines += ["", f"- {it['id']} gold={it['gold']['answer']!r} proof={it['meta']['proof_span'][:140]!r}", f"  prompt: {it['prompt'][:420]}"]
    lines += [
        "",
        "## Known risks",
        "- A hearing or comment date may also appear on an agency website; the question names a field that the register prints, not one that only it prints.",
        "- NY: the Register text carries no agency header the extractor can read, so NY prompts identify the notice by I.D. No. or by printed Subject plus Proposed Action. NY comment periods are relative ('60 days after publication'), so no NY deadline questions.",
        "- MN: hearings are mostly conditional (held only if 25 people request one), so MN asks deadlines, Revisor's IDs and docket numbers, not hearing dates.",
        "- VA and NY gold rests on pdftotext -raw; page furniture lines are removed before block detection. Two-column interleaving would break the gold-in-block assert, which rejected such cases.",
        "- Filings that name petitioners or appellants (WA) or whose NY subject mentions a petition or appeal are skipped; no personal name appears in any prompt or gold.",
        "- WA agency names are title-cased from the register's capitals, so small differences such as 'Of' vs 'of' are cosmetic.",
        "- Sources hold whole issue files for VA, NY and MN and single filings for WA, byte for byte, with sha256 in meta.",
    ]
    REPORT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "build")
