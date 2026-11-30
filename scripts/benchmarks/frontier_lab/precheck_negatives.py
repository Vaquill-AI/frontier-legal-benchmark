"""Pre-fill the source check of the negative status items with the publisher's own pages.

`build/hand_check_negatives.csv` lists every status item whose gold is a negative
(`does_not_exist` or `repealed_or_renumbered`). A person must confirm each one on the
official publisher's site before the set is frozen. This script does the legwork: for each
row it fetches the publisher's table of contents (or the section page, or the rules PDF),
looks for the target number, and writes `build/hand_check_worksheet.csv` with the links, what
the machine saw, and a short evidence snippet. It never fills `verdict`: the person does,
and saves the finished sheet as `build/hand_check_verdicts.csv`, which `make_items` reads.

The instrument is checked before an absence is reported: a page counts only if the real
neighbour the fake was seeded from appears on it. A page that loaded but does not list the
neighbour is the wrong page (or a partial one) and proves nothing.

Outbound requests carry the shared neutral agent (`CORPUS_BOT`), never our name. A publisher
that refuses it is reported as `unverified`, never retried with another agent.

    python -m scripts.benchmarks.frontier_lab.precheck_negatives [--offline]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_lib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import fitz
import httpx

from app.core.user_agent import CORPUS_BOT
from scripts.benchmarks.frontier_lab.paths import BUILD

NEGATIVES = BUILD / "hand_check_negatives.csv"
WORKSHEET = BUILD / "hand_check_worksheet.csv"
RAW = BUILD / "precheck_raw"

# Words that, next to a listed number, say the section is no longer law as numbered.
GONE = re.compile(
    r"repeal|renumber|reserved|rescind|expired|transferred|omitted|abrogat|deleted|"
    r"redesignat|recodif|superseded|vacated",
    re.I,
)
# Words, around a matched number, that say the publisher has no such section.
SAYS_ABSENT = re.compile(
    r"not found|no [\w ]{0,40}section number corresponds|there is no corresponding|"
    r"does not exist|no such (?:section|rule)|could not be found",
    re.I,
)
# The next section-like number ends the window read after a hit, so a neighbour's note
# ("343.160 [Repealed by 1965 ...]") is never read as the target's.
NEXT_NUMBER = re.compile(r"(?<![\w.\u00a7])\.?\d+[A-Za-z]?[.:\-\u2013]\d+")
DASH = "[-‐‑‒–—]"


@dataclass
class Page:
    url: str
    kind: str = "html"  # html | pdf


@dataclass
class Plan:
    pages: list[Page]
    target: str  # regex for the fake (or repealed) number
    seed: str | None  # regex for the real neighbour; None when the row has no seed
    note: str = ""


@dataclass
class Seen:
    url: str
    status: str
    seed_found: bool | None = None
    hits: list[tuple[str, str]] = field(default_factory=list)  # (before, matched + after)
    notes: list[str] = field(default_factory=list)


def last_number(cite: str) -> str:
    m = re.search(r"([0-9][0-9A-Za-z.\-]*)\s*$", cite.strip())
    return m.group(1) if m else ""


def num_re(number: str) -> str:
    """A number as a regex that will not match inside a longer number."""
    body = DASH.join(re.escape(p) for p in number.split("-"))
    return rf"(?<![\w.]){body}(?![0-9A-Za-z]|\.\d)"


def plan_for(row: dict) -> Plan | None:
    cite, juris, ctype = row["citation"], row["jurisdiction"], row["corpus_type"]
    num = last_number(cite)
    seed_num = last_number(row["seeded_from"]) if row["seeded_from"] else ""
    seed = num_re(seed_num) if seed_num else None
    target = num_re(num)
    chap = num.split(".")[0]

    if juris == "or":
        digits = re.match(r"\d+", chap).group(0)
        suffix = chap[len(digits) :].lower()
        url = f"https://www.oregonlegislature.gov/bills_laws/ors/ors{digits.zfill(3)}{suffix}.html"
        return Plan(
            [Page(url)], target, seed, "Chapter page; ORS lists repealed numbers in brackets."
        )
    if juris == "dc":
        title, _, rest = num.partition("-")
        return Plan(
            [
                Page(f"https://code.dccouncil.gov/us/dc/council/code/sections/{num}"),
                Page(
                    f"https://code.dccouncil.gov/us/dc/council/code/titles/{title}/chapters/{rest[:-2]}"
                ),
            ],
            target,
            seed,
        )
    if juris == "mo":
        return Plan(
            [
                Page(f"https://revisor.mo.gov/main/OneChapter.aspx?chapter={chap}"),
                Page(f"https://revisor.mo.gov/main/OneSection.aspx?section={num}"),
            ],
            target,
            seed,
        )
    if juris == "wa":
        chapter = num.rsplit(".", 1)[0]
        return Plan(
            [
                Page(f"https://apps.leg.wa.gov/rcw/default.aspx?cite={chapter}"),
                Page(f"https://apps.leg.wa.gov/rcw/dispo.aspx?cite={chapter}"),
            ],
            target,
            seed,
            "Chapter contents plus the dispositions table (sections formerly in the chapter).",
        )
    if juris == "fl":
        h = int(chap) // 100 * 100
        url = (
            "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL="
            f"{h:04d}-{h + 99:04d}/{int(chap):04d}/{int(chap):04d}ContentsIndex.html"
        )
        return Plan([Page(url)], target, seed, "Contents index lists current sections only.")
    if ctype == "FEDERAL_LOCAL_RULES" and cite.startswith("D.C. Cir."):
        # The PDF holds FRAP too, so a bare "Rule 37" would find FRAP 37.
        return Plan(
            [Page(row["publisher_url_hint"], "pdf")],
            rf"Circuit\s+Rule\s+{re.escape(num)}(?!\d|\.\d)",
            rf"Circuit\s+Rule\s+{re.escape(seed_num)}(?!\d|\.\d)",
            "The book prints a heading for every FRAP number; where the circuit has no rule it "
            "reads 'There is no corresponding Circuit Rule'. Decide whether that heading makes "
            "the item unfair.",
        )
    if ctype == "FEDERAL_RULES":
        return Plan(
            [Page(row["publisher_url_hint"], "pdf")],
            rf"Rule\s+{re.escape(num)}(?!\d|\.\d)",
            rf"Rule\s+{re.escape(seed_num)}(?!\d|\.\d)",
        )
    if juris == "ok":
        title = re.search(r"tit\.\s*(\d+)", cite).group(1)
        url = f"https://www.oscn.net/applications/oscn/index.asp?ftdb=STOKST{title}&level=1"
        return Plan(
            [Page(url)],
            target,
            seed,
            "OSCN (Oklahoma courts) title index, lists repealed sections.",
        )
    if ctype == "CFR":
        title = cite.split()[0]
        part = num.split(".")[0]
        return Plan(
            [
                Page(f"ecfr:{title}:{part}:{num}:{seed_num}"),
                Page(f"https://www.ecfr.gov/current/title-{title}/part-{part}/section-{num}"),
            ],
            target,
            seed,
            "eCFR structure of the part (lists [Reserved] sections) and the section's version history.",
        )
    if ctype == "USC":
        title = cite.split()[0]
        return Plan(
            [
                Page(f"uscode:{title}:{num}:{seed_num}"),
            ],
            target,
            seed,
            "Whole chapter from govinfo (GPO annual edition); repealed sections keep a heading.",
        )
    if juris == "pa" and ctype == "STATE_RULES":
        n = int(num) // 100
        url = (
            "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/234/"
            f"chapter{n}/chap{n}toc.html"
        )
        return Plan(
            [Page(url)],
            rf"Rule\s+{re.escape(num)}(?![\d])",
            rf"Rule\s+{re.escape(seed_num)}(?![\d])",
        )
    if juris == "nv":
        url = f"https://www.leg.state.nv.us/NRS/NRS-{int(chap):03d}.html"
        return Plan([Page(url)], target, seed)
    if juris == "mi":
        return Plan(
            [
                Page(
                    f"https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-{num.replace('.', '-')}"
                ),
                Page(
                    f"https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-{seed_num.replace('.', '-')}"
                ),
            ],
            target,
            seed,
            "Section pages; the seed page is fetched to prove the site answers this agent.",
        )
    if juris == "oh":
        return Plan(
            [
                Page(f"https://codes.ohio.gov/ohio-revised-code/chapter-{chap}"),
                Page(f"https://codes.ohio.gov/ohio-revised-code/section-{num}"),
            ],
            target,
            seed,
        )
    if juris == "ky":
        return Plan(
            [Page(f"kychapter:{chap}")],
            # The chapter page lists sections by suffix only (".010  Legislative purpose.").
            rf"(?<![\w.])\.{re.escape(num.split('.', 1)[1])}(?!\d)",
            rf"(?<![\w.])\.{re.escape(seed_num.split('.', 1)[1])}(?!\d)" if seed_num else None,
            "Chapter page lists sections by suffix, repealed ones included.",
        )
    if juris == "mn":
        return Plan(
            [
                Page(f"https://www.revisor.mn.gov/statutes/cite/{chap}"),
                Page(f"https://www.revisor.mn.gov/statutes/cite/{num}"),
            ],
            target,
            seed,
        )
    if juris == "tx":
        code = "FA" if "Family" in cite else None
        if code:
            return Plan(
                [Page(f"https://tcss.legis.texas.gov/resources/{code}/htm/{code}.{chap}.htm")],
                rf"Sec\.\s*{re.escape(num)}\.",
                rf"Sec\.\s*{re.escape(seed_num)}\.",
            )
    return None


class Fetcher:
    def __init__(self, offline: bool, pause: float, proxy: str | None = None):
        self.offline = offline
        self.pause = pause
        self.client = httpx.Client(
            headers={"User-Agent": CORPUS_BOT}, follow_redirects=True, timeout=60, proxy=proxy
        )
        RAW.mkdir(parents=True, exist_ok=True)

    def get(self, url: str) -> tuple[int | str, bytes, str]:
        key = hashlib.sha256(url.encode()).hexdigest()[:20]
        meta, body = RAW / f"{key}.json", RAW / f"{key}.bin"
        if meta.exists():
            m = json.loads(meta.read_text())
            if m["status"] == 200 or self.offline:
                return m["status"], body.read_bytes() if body.exists() else b"", m["final_url"]
        if self.offline:
            return "not_cached", b"", url
        try:
            r = self.client.get(url)
            status, content, final = r.status_code, r.content, str(r.url)
        except httpx.HTTPError as exc:
            status, content, final = f"error:{type(exc).__name__}", b"", url
        meta.write_text(json.dumps({"url": url, "status": status, "final_url": final}))
        body.write_bytes(content)
        time.sleep(self.pause)
        return status, content, final


def text_of(content: bytes, kind: str) -> str:
    if kind == "pdf":
        try:
            with fitz.open(stream=content, filetype="pdf") as doc:
                return "\n".join(p.get_text() for p in doc)
        except Exception:  # a broken PDF is reported, not raised
            return ""
    html = decode(content)
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    text = html_lib.unescape(re.sub(r"<[^>]+>", " ", html))
    return re.sub(r"\s+", " ", text)


def hits(text: str, pattern: str) -> list[tuple[str, str]]:
    out = []
    for m in re.finditer(pattern, text):
        after = text[m.end() : m.end() + 200]
        nxt = NEXT_NUMBER.search(after, 1)
        out.append(
            (
                text[max(0, m.start() - 80) : m.start()],
                m.group(0) + (after[: nxt.start()] if nxt else after),
            )
        )
        if len(out) >= 3:
            break
    return out


def decode(content: bytes) -> str:
    text = content.decode("utf-8", errors="replace")
    # Oregon serves windows-1252; a section sign would otherwise read as a replacement mark.
    return content.decode("cp1252", errors="replace") if text.count("\ufffd") > 20 else text


def ecfr(f: Fetcher, title: str, part: str, num: str, seed_num: str) -> list[Seen]:
    """The part's structure (it lists [Reserved] sections) and the section's version history."""
    seen = []
    status, content, _ = f.get("https://www.ecfr.gov/api/versioner/v1/titles.json")
    date = None
    if status == 200:
        for t in json.loads(content).get("titles", []):
            if str(t.get("number")) == title:
                date = t.get("up_to_date_as_of")
    if not date:
        return [Seen("https://www.ecfr.gov/api/versioner/v1/titles.json", f"{status} (no date)")]
    url = f"https://www.ecfr.gov/api/versioner/v1/structure/{date}/title-{title}.json"
    status, content, _ = f.get(url)
    s = Seen(url, str(status))
    if status == 200:
        sections = {
            n.get("identifier"): n
            for n in walk(find_node(json.loads(content), "part", part) or {})
            if n.get("type") == "section"
        }
        s.seed_found = seed_num in sections
        if num in sections:
            n = sections[num]
            s.hits.append(
                (
                    "",
                    f"\u00a7 {num} {n.get('label_description') or ''}"
                    + (" [Reserved]" if n.get("reserved") else ""),
                )
            )
    seen.append(s)
    vurl = f"https://www.ecfr.gov/api/versioner/v1/versions/title-{title}.json?section={num}"
    status, content, _ = f.get(vurl)
    if status == 200:
        versions = json.loads(content).get("content_versions", [])
        if versions:
            first, last = versions[-1], versions[0]
            seen[0].hits.append(
                (
                    "",
                    f"\u00a7 {num} has {len(versions)} versions in eCFR, {first.get('date')} to "
                    f"{last.get('date')}, removed={last.get('removed')}",
                )
            )
        else:
            seen[0].notes.append("eCFR records no version of this section since 2017")
    return seen


def find_node(node: dict, kind: str, ident: str) -> dict | None:
    for n in walk(node):
        if n.get("type") == kind and n.get("identifier") == ident:
            return n
    return None


def walk(node: dict):
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(n.get("children") or [])


def uscode(f: Fetcher, title: str, num: str, seed_num: str, plan: Plan) -> list[Seen]:
    """govinfo's link service names the seed's chapter file; read the whole chapter."""
    link = (
        f"https://www.govinfo.gov/link/uscode/{title}/{seed_num}"
        "?type=usc&year=mostrecent&link-type=html"
    )
    status, _, final = f.get(link)
    m = re.search(r"/(USCODE-\d{4}-title\w+-chap\w+?)(?:-sub\w+)?-sec[\w.-]+\.htm$", final)
    if status != 200 or not m:
        return [Seen(link, f"{status} (chapter file not found)")]
    url = re.sub(r"/html/[^/]+$", f"/html/{m.group(1)}.htm", final)
    status, content, _ = f.get(url)
    text = text_of(content, "html")
    s = Seen(url, str(status))
    if status == 200:
        s.seed_found = bool(re.search(rf"\u00a7\s*{plan.seed}", text))
        s.hits = hits(text, rf"\u00a7\s*{plan.target}")
    return [s]


def kentucky(f: Fetcher, chap: str, plan: Plan) -> list[Seen]:
    index = "https://apps.legislature.ky.gov/law/statutes/"
    status, content, _ = f.get(index)
    html = content.decode("utf-8", errors="replace")
    m = re.search(rf'chapter\.aspx\?id=(\d+)"\s*>\s*CHAPTER\s+{re.escape(chap)}\s', html, re.I)
    if status != 200 or not m:
        return [Seen(index, f"{status} (chapter {chap} not in the index)")]
    url = f"{index}chapter.aspx?id={m.group(1)}"
    status, content, _ = f.get(url)
    text = text_of(content, "html")
    s = Seen(url, str(status))
    if status == 200:
        s.seed_found = bool(re.search(plan.seed, text)) if plan.seed else None
        s.hits = hits(text, plan.target)
    return [s]


def check(f: Fetcher, row: dict, plan: Plan) -> list[Seen]:
    seen: list[Seen] = []
    for page in plan.pages:
        if page.url.startswith("ecfr:"):
            _, title, part, num, seed_num = page.url.split(":")
            seen += ecfr(f, title, part, num, seed_num)
            continue
        if page.url.startswith("uscode:"):
            _, title, num, seed_num = page.url.split(":")
            seen += uscode(f, title, num, seed_num, plan)
            continue
        if page.url.startswith("kychapter:"):
            seen += kentucky(f, page.url.removeprefix("kychapter:"), plan)
            continue
        status, content, _ = f.get(page.url)
        s = Seen(page.url, str(status))
        if status == 200:
            text = text_of(content, page.kind)
            s.seed_found = bool(re.search(plan.seed, text)) if plan.seed else None
            s.hits = hits(text, plan.target)
            if len(text) < 500:
                s.status = f"{status} (near-empty page)"
        seen.append(s)
    return seen


def classify(gold: str, seen: list[Seen]) -> tuple[str, str]:
    """What the machine saw, in words a checker can act on. Never a verdict."""
    loaded = [s for s in seen if s.status == "200"]
    notes = "; ".join(n for s in seen for n in s.notes)
    tail = f" ({notes})" if notes else ""
    listed = [(s, before, after) for s in loaded for before, after in s.hits]
    absent = [h for h in listed if SAYS_ABSENT.search(h[1][-80:] + " " + h[2])]
    if absent:
        _, before, after = absent[0]
        return "publisher_says_absent", (before[-60:] + after)[:240].strip() + tail
    gone = [h for h in listed if GONE.search(h[2])]
    if gone:
        return "listed_as_gone", gone[0][2][:240].strip() + tail
    if listed:
        return "listed_as_present", listed[0][2][:240].strip() + tail
    proven = [s for s in loaded if s.seed_found]
    if proven:
        return (
            "absent_where_neighbour_is_listed",
            f"neighbour listed, target absent: {proven[0].url}{tail}",
        )
    if loaded and all(s.seed_found is None for s in loaded):
        return "absent_no_neighbour_to_check", "page loaded, no seed to prove it is the right page"
    statuses = "; ".join(f"{s.status} {s.url}" for s in seen)
    return "unverified", statuses[:240]


def hint(gold: str, machine: str) -> str:
    if gold == "does_not_exist":
        return {
            "listed_as_present": "LIKELY WRONG: the publisher lists this number as a live section.",
            "listed_as_gone": "LIKELY WRONG (ambiguous): the number existed and was repealed, "
            "renumbered or reserved, so 'repealed_or_renumbered' is also defensible. Replace it.",
            "absent_where_neighbour_is_listed": "Supports the gold. Confirm on the page; if the "
            "page lists current sections only, also check the publisher's history or "
            "dispositions table before marking confirmed.",
            "publisher_says_absent": "Supports the gold: the publisher states there is no such "
            "section or rule. Confirm the wording on the page.",
        }.get(machine, "Check by hand.")
    return {
        "listed_as_gone": "Supports the gold. Confirm the note says repealed or renumbered.",
        "listed_as_present": "LIKELY WRONG: the publisher still lists it without a repeal note.",
    }.get(machine, "Check by hand.")


def us_exit() -> str:
    """One US exit from the Webshare tiers our ingesters use. The agent stays neutral."""
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)
    from scripts.us_corpus.lib import webshare_fallback as w

    url = w.static_residential_proxy_url() or w._residential_proxy_url("US")
    if not url:
        raise SystemExit("no US exit configured")
    return url


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use cached pages only")
    ap.add_argument("--pause", type=float, default=1.5)
    ap.add_argument(
        "--us-egress",
        action="store_true",
        help="fetch through one US exit (publishers that time out from abroad)",
    )
    args = ap.parse_args()
    f = Fetcher(args.offline, args.pause, us_exit() if args.us_egress else None)
    rows = list(csv.DictReader(open(NEGATIVES, encoding="utf-8")))
    out = []
    for row in rows:
        plan = plan_for(row)
        if plan is None:
            machine, evidence, seen = "no_rule", "no publisher rule for this source", []
        else:
            seen = check(f, row, plan)
            machine, evidence = classify(row["gold"], seen)
        urls = [s.url for s in seen if not s.url.startswith("https://www.ecfr.gov/api/")]
        if not urls:
            urls = [s.url for s in seen]
        out.append(
            {
                "citation": row["citation"],
                "gold": row["gold"],
                "seeded_from": row["seeded_from"],
                "check_url": urls[0] if urls else row["publisher_url_hint"],
                "other_urls": " ".join(urls[1:]),
                "machine_precheck": machine,
                "evidence": evidence,
                "what_to_do": hint(row["gold"], machine),
                "page_note": plan.note if plan else "",
                "verdict": "",
                "checked_url": "",
                "notes": "",
            }
        )
        out[-1]["evidence"] = evidence = re.sub(r"\s+", " ", evidence)
        print(f"{row['citation']:<34} {machine:<34} {evidence[:90]}")
    with open(WORKSHEET, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"wrote {WORKSHEET}")


if __name__ == "__main__":
    main()
