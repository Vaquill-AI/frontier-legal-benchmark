"""Stage 3c: did a "fabricated" section ever exist? (repealed or renumbered numbers)

`verify_fabricated` shows our resolver does not hold a citation, and `precheck_negatives` shows the
publisher's CURRENT table of contents does not list it. Neither can prove the number never existed:
Fla. Stat. 810.04 (cited in State v. Hicks, 421 So. 2d 510) and Ohio Rev. Code 2301.19 were real
sections that were later repealed. This stage searches our own production Data API for evidence the
number was once law:

1. US case-law full text (`POST /api/v1/us/cases/search`, 4 credits per page): the number as an
   exact phrase AND the code's name (`"810.04" "Florida Statutes"`), filtered to the state's courts.
2. Session laws (`POST /api/v1/us/session-laws/search`, 4 credits per page): an act whose snippet
   or `amendedSections` names the number.

A hit counts only when the passage holds the exact number as its own token (810.041 and 1810.04
do not match 810.04) AND either the passage names the code, or the opinion does (the query ANDed
the code name, so the opinion holds both). Verdict `existed` carries the evidence.

`no_history_found` is NOT proof of absence: our case-law and session-law coverage is partial, and a
number repealed before any indexed opinion cited it leaves no trace here. It only means this check
found nothing. Citations whose format has no number to search (court rules, ILCS) get
`unsupported`, which `make_items` lets through; a citation never read at all is refused.

Cached per citation under `build/history_raw/` so a rerun never re-pays. Dry run by default.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.history_check --apply [--only CITE ...]
"""

from __future__ import annotations

import argparse
import csv
import json
import re

import httpx

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.fetch_gold import BUILD, DEFAULT_BASE, api_key

OUT = BUILD / "history_raw"
CSV_OUT = BUILD / "history_check.csv"
CASE_SEARCH = "/api/v1/us/cases/search"
SESSION_SEARCH = "/api/v1/us/session-laws/search"
CASE_CREDITS = 4
SESSION_CREDITS = 4
MAX_CASE_QUERIES = 2
CREDIT_CAP = 200

# (citation regex with a named `num` group, state or None, code-name phrases to search and match)
CODES: list[tuple[str, str | None, list[str]]] = [
    (r"^Fla\. Stat\. § (?P<num>[\d.]+)$", "fl", ["Florida Statutes", "Fla. Stat."]),
    (r"^Ohio Rev\. Code § (?P<num>[\d.]+)$", "oh", ["Revised Code", "R.C."]),
    (r"^ORS (?P<num>[\d.A-Z]+)$", "or", ["ORS", "Oregon Revised Statutes"]),
    (r"^Mo\. Rev\. Stat\. § (?P<num>[\d.]+)$", "mo", ["RSMo", "Revised Statutes of Missouri"]),
    (r"^RCW (?P<num>[\d.A-Z]+)$", "wa", ["RCW", "Revised Code of Washington"]),
    (r"^Nev\. Rev\. Stat\. § (?P<num>[\d.]+)$", "nv", ["NRS", "Nevada Revised Statutes"]),
    (r"^KRS § (?P<num>[\d.]+)$", "ky", ["KRS", "Kentucky Revised Statutes"]),
    (r"^Mich\. Comp\. Laws § (?P<num>[\d.]+)$", "mi", ["MCL", "Michigan Compiled Laws"]),
    (r"^Okla\. Stat\. tit\. \d+, § (?P<num>[\d.-]+)$", "ok", ["O.S.", "Oklahoma Statutes"]),
    (r"^Tex\. Family Code § (?P<num>[\d.]+)$", "tx", ["Family Code", "Tex. Fam. Code"]),
    (r"^Minn\. Stat\. § (?P<num>[\d.]+)$", "mn", ["Minnesota Statutes", "Minn. Stat."]),
    (r"^Wis\. Stat\. § (?P<num>[\d.]+)$", "wi", ["Wisconsin Statutes", "Wis. Stat."]),
    (r"^WAC (?P<num>[\d-]+)$", "wa", ["WAC", "Washington Administrative Code"]),
    (r"^OAR (?P<num>[\d-]+)$", "or", ["OAR", "Oregon Administrative Rules"]),
    (r"^(?P<title>\d+) C\.F\.R\. § (?P<num>[\d.]+)$", None, ["C.F.R.", "CFR"]),
    (r"^(?P<title>\d+) U\.S\.C\. § (?P<num>[\d.]+)$", None, ["U.S.C.", "U.S.C.A.", "USC"]),
]


def parse_citation(cite: str) -> dict | None:
    """The number to look for, the state to filter on and the code names, or None (unsupported)."""
    for pattern, state, names in CODES:
        m = re.match(pattern, cite.strip())
        if m:
            title = m.groupdict().get("title")
            # A federal number means nothing without its title: "Claims 336 ... 35 U.S.C." is not
            # 11 U.S.C. § 336 (2026-11-30). The title becomes part of every code name.
            if title:
                names = [f"{title} {n}" for n in names]
            return {"number": m.group("num"), "state": state, "names": names}
    return None


def number_in(text: str, number: str) -> bool:
    """The exact number as its own token: 810.041 and 1810.04 do not contain 810.04."""
    pat = rf"(?<![\w.\-]){re.escape(number)}(?![\w\-]|\.\d)"
    return re.search(pat, text) is not None


def names_in(text: str, names: list[str]) -> bool:
    low = text.lower()
    return any(n.lower() in low for n in names)


def cited_in(text: str, number: str, names: list[str]) -> bool:
    """The code name directly before the number, as a citation prints it ("Fla. Stat. § 810.04",
    "20 C.F.R. § 416.936"). A number and a code name merely in the same passage are not enough:
    "Fin. Code, § 12105 ... 33 U.S.C. § 1251" named a California code, not 42 U.S.C. § 12105."""
    for n in names:
        pat = (
            rf"{re.escape(n)}\s*(?:,\s*)?(?:§+|[Ss]ec(?:tion)?s?\.?)?\s*"
            rf"{re.escape(number)}(?![\w\-]|\.\d)"
        )
        # Or after it: "section 810.04, Florida Statutes (1979)".
        after = rf"(?<![\w.\-]){re.escape(number)}\s*,?\s*(?:of\s+(?:the\s+)?)?{re.escape(n)}"
        if re.search(pat, text, re.I) or re.search(after, text, re.I):
            return True
    return False


def classify_passage(
    text: str, number: str, names: list[str], *, opinion_has_name: bool
) -> str | None:
    """`strong` (number and code name in the passage), `opinion` (number in the passage, the
    query already required the code name in the same opinion) or None (number absent or only
    a neighbouring number)."""
    if not number_in(text, number):
        return None
    if cited_in(text, number, names):
        return "strong"
    return "opinion" if opinion_has_name else None


def case_evidence(
    results: list[dict], number: str, names: list[str], *, name_in_query: bool
) -> dict | None:
    best: dict | None = None
    for hit in results:
        case = hit.get("case") or {}
        for p in hit.get("passages") or []:
            kind = classify_passage(
                p.get("text") or "", number, names, opinion_has_name=name_in_query
            )
            if kind is None:
                continue
            ev = {
                "source": "case_law",
                "strength": kind,
                "case": case.get("caseName"),
                "citations": case.get("citations"),
                "case_id": case.get("caseId"),
                "decision_date": case.get("decisionDate"),
                "snippet": (p.get("text") or "")[:300],
            }
            if kind == "strong":
                return ev
            best = best or ev
    return best


def session_evidence(results: list[dict], number: str, names: list[str]) -> dict | None:
    for r in results:
        snippet = ((r.get("passage") or {}).get("snippet")) or ""
        amended = [a for a in r.get("amendedSections") or [] if number_in(a, number)]
        if (number_in(snippet, number) and names_in(snippet, names)) or amended:
            return {
                "source": "session_law",
                "strength": "strong",
                "session_law_id": r.get("sessionLawId"),
                "citation": r.get("citation"),
                "amended_sections": amended,
                "snippet": snippet[:300],
            }
    return None


def history_verdict(rec: dict | None) -> str | None:
    return None if rec is None else rec.get("verdict")


def search_one(client: httpx.Client, cite: str) -> tuple[dict, int]:
    spec = parse_citation(cite)
    if spec is None:
        return {"citation": cite, "verdict": "unsupported", "evidence": None, "calls": []}, 0
    number, state, names = spec["number"], spec["state"], spec["names"]
    credits, calls, evidence = 0, [], None
    for name in names[:MAX_CASE_QUERIES]:
        body = {"query": f'"{number}" "{name}"', "limit": 10, "passages": 3}
        if state:
            body["state"] = state
        resp = client.post(CASE_SEARCH, json=body)
        calls.append({"route": CASE_SEARCH, "body": body, "status": resp.status_code})
        if resp.status_code != 200:
            continue
        # Keep the answer, so a later change to the matching re-reads the cache for free.
        calls[-1]["results"] = resp.json().get("results") or []
        credits += resp.json().get("creditsConsumed") or CASE_CREDITS
        evidence = case_evidence(
            resp.json().get("results") or [], number, names, name_in_query=True
        )
        if evidence and evidence["strength"] == "strong":
            break
    if evidence is None and state:
        body = {"query": f'"{number}"', "jurisdiction": state.upper(), "limit": 10}
        resp = client.post(SESSION_SEARCH, json=body)
        calls.append({"route": SESSION_SEARCH, "body": body, "status": resp.status_code})
        if resp.status_code == 200:
            calls[-1]["results"] = resp.json().get("results") or []
            credits += SESSION_CREDITS
            evidence = session_evidence(resp.json().get("results") or [], number, names)
    errors = [c for c in calls if c["status"] != 200]
    if evidence is None and errors:
        verdict = "error"
    else:
        # Only a citation printed as a citation proves the section existed. A number in an
        # opinion that names the code elsewhere is `possible`: make_items refuses it all the
        # same (a lost candidate is cheap), but the source check reads it as a lead, not a fact.
        verdict = (
            "no_history_found"
            if evidence is None
            else "existed"
            if evidence["strength"] == "strong"
            else "possible"
        )
    return {"citation": cite, "verdict": verdict, "evidence": evidence, "calls": calls}, credits


def worst_case_credits(cite: str) -> int:
    spec = parse_citation(cite)
    if spec is None:
        return 0
    return CASE_CREDITS * min(MAX_CASE_QUERIES, len(spec["names"])) + (
        SESSION_CREDITS if spec["state"] else 0
    )


def write_csv(cands: list[dict]) -> None:
    with open(CSV_OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["citation", "verdict", "evidence"])
        for c in cands:
            path = OUT / f"{c['key']}.json"
            if not path.exists():
                continue
            rec = json.loads(path.read_text())
            ev = rec.get("evidence")
            text = "" if not ev else json.dumps(ev, ensure_ascii=False, sort_keys=True)
            w.writerow([c["fake_citation"], rec["verdict"], text])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--only", nargs="*", help="check only these citations")
    ap.add_argument("--max-credits", type=int, default=CREDIT_CAP)
    args = ap.parse_args()
    cands = [
        json.loads(line)
        for line in (BUILD / "fab_candidates.jsonl").read_text().splitlines()
        if line
    ]
    if args.only:
        cands = [c for c in cands if c["fake_citation"] in set(args.only)]
    todo = [c for c in cands if not (OUT / f"{c['key']}.json").exists()]
    worst = sum(worst_case_credits(c["fake_citation"]) for c in todo)
    print(f"{len(cands)} candidates, {len(todo)} not checked, up to {worst} credits")
    for c in todo:
        print(f"  {c['fake_citation']}: {parse_citation(c['fake_citation'])}")
    if not args.apply:
        print("plan only; pass --apply to make the calls")
        write_csv(cands)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    spent = 0
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    with httpx.Client(base_url=args.base_url, headers=headers, timeout=120) as client:
        for c in todo:
            if spent + worst_case_credits(c["fake_citation"]) > args.max_credits:
                print(f"stopping before {c['fake_citation']}: cap {args.max_credits} credits")
                break
            rec, credits = search_one(client, c["fake_citation"])
            spent += credits
            if rec["verdict"] != "error":
                (OUT / f"{c['key']}.json").write_text(json.dumps(rec, ensure_ascii=False))
            print(f"{c['fake_citation']}: {rec['verdict']} ({credits} credits)")
    print(f"credits spent: {spent}")
    write_csv(cands)


if __name__ == "__main__":
    main()
