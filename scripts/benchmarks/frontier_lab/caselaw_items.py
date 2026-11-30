"""Round 2, case-law task family (K1_exists, K2_identify, K3_cite) built from OUR case-law Data API.

K1_exists   a reporter citation: does the case exist? Real ones are drawn from our database,
            fabricated ones are plausible volume/reporter/page combinations that the citation
            resolver (`POST /us/cases/resolve`) answers `not_found`; anything else is dropped.
K2_identify a real reporter citation: name the court and the decision year.
K3_cite     case name + court + year: give the reporter citation (gold: every citation we hold).

Only the production Data API is used (never the case-law database). Every raw response is cached
one file per call under `build_r2/caselaw_raw/`, so a rerun costs nothing. Sampling is seeded and
the whole window schedule is generated up front, so the same seed asks the same questions.

Dry run by default: prints the call and credit plan and exits. `--apply` makes the calls.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.caselaw_items            # plan only
    .venv/bin/python -m scripts.benchmarks.frontier_lab.caselaw_items --apply    # call production

Known limit of K1 negatives: "fabricated" means our resolver holds nothing for the citation and the
reporter is one whose real citations resolve in our data. It is not proof that no such case was ever
printed, and the summary says so.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import re
import sys
from collections import Counter
from typing import TYPE_CHECKING, Any

import httpx

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.fetch_gold import DEFAULT_BASE, REPO, api_key

if TYPE_CHECKING:
    from pathlib import Path

BUILD_R2 = REPO / "docs" / "benchmarks" / "frontier-lab-legal-benchmark" / "build_r2"
RAW = BUILD_R2 / "caselaw_raw"
ITEMS_OUT = BUILD_R2 / "caselaw_items.jsonl"
SUMMARY_OUT = BUILD_R2 / "caselaw_summary.json"
ERRORS_LOG = RAW / "_errors.jsonl"

PREFIX = "/api/v1/us"
SEED = 20261130
CREDIT_BUDGET = 15_000
LIST_CREDITS = 1
RESOLVE_CREDITS = 2
RESOLVE_BATCH = 50
WINDOW_CAP = 1500
UNIQUENESS_PAGE_CAP = 8
CONCURRENCY = 4

YEAR_MIN, YEAR_MAX = 1925, 2025

TIERS = ("scotus", "federal_circuit", "state_high", "state_appellate")
TIER_SHARE = {"scotus": 0.10, "federal_circuit": 0.40, "state_high": 0.28, "state_appellate": 0.22}

K1_REAL, K1_FAKE, K2_N, K3_N = 55, 45, 100, 100
SLACK = 1.8  # candidates collected per tier beyond the quota, to survive the filters
FAKE_TRIES = 120

FEDERAL_COURTS = {
    "scotus": ["US_FED_SCOTUS"],
    "federal_circuit": [f"US_FED_CA{i}" for i in range(1, 12)] + ["US_FED_CADC", "US_FED_CAFC"],
}
STATE_DENY = re.compile(
    r"COMMISSION|TERMS|WCCA|STATE_BAR|DISTRICT_APPELLATE|APPELLATE_DIVISION_SUPERIOR|ERRORS"
    r"|IMPEACHMENTS|APPELLATE_DIVISION_SUPREME|SUPERIOR_APPELLATE",
)

# Reporters we accept for a citation: volume, reporter, first page.
CITE_RE = re.compile(r"^(\d{1,4}) (.+?) (\d{1,5})$")
PREFERRED_REPORTERS = (
    "U.S.",
    "S. Ct.",
    "L. Ed.",
    "L. Ed. 2d",
    "F.",
    "F.2d",
    "F.3d",
    "F.4th",
    "A.",
    "A.2d",
    "A.3d",
    "N.E.",
    "N.E.2d",
    "N.E.3d",
    "N.W.",
    "N.W.2d",
    "N.W.3d",
    "P.",
    "P.2d",
    "P.3d",
    "S.E.",
    "S.E.2d",
    "S.W.",
    "S.W.2d",
    "S.W.3d",
    "So.",
    "So. 2d",
    "So. 3d",
    "Cal. Rptr.",
    "Cal. Rptr. 2d",
    "Cal. Rptr. 3d",
    "Cal.",
    "Cal. 2d",
    "Cal. 3d",
    "Cal. 4th",
    "Cal. App.",
    "Cal. App. 2d",
    "Cal. App. 3d",
    "Cal. App. 4th",
    "N.Y.",
    "N.Y.2d",
    "N.Y.3d",
    "A.D.",
    "A.D.2d",
    "A.D.3d",
    "Ill. 2d",
    "Ill. App. 3d",
    "Mass.",
    "Pa.",
    "Wash. 2d",
    "Tex.",
    "Ohio St. 3d",
    "N.J.",
    "Mich.",
    "Wis. 2d",
)
REPORTER_ORDER = {r: i for i, r in enumerate(PREFERRED_REPORTERS)}

# Fabrication ranges: (reporter, volume lo, volume hi, page lo, page hi, tier label).
FAKE_REPORTERS: list[tuple[str, int, int, int, int, str]] = [
    ("U.S.", 1, 590, 1, 950, "scotus"),
    ("F.2d", 1, 999, 1, 1300, "federal_circuit"),
    ("F.3d", 1, 999, 1, 1500, "federal_circuit"),
    ("F.4th", 1, 100, 1, 1400, "federal_circuit"),
    ("A.2d", 1, 999, 1, 1300, "state_reporter"),
    ("A.3d", 1, 330, 1, 1300, "state_reporter"),
    ("N.E.2d", 1, 999, 1, 1300, "state_reporter"),
    ("N.W.2d", 1, 999, 1, 1100, "state_reporter"),
    ("P.2d", 1, 999, 1, 1300, "state_reporter"),
    ("P.3d", 1, 550, 1, 1300, "state_reporter"),
    ("S.E.2d", 1, 900, 1, 1100, "state_reporter"),
    ("S.W.2d", 1, 999, 1, 1100, "state_reporter"),
    ("S.W.3d", 1, 700, 1, 1100, "state_reporter"),
    ("So. 2d", 1, 999, 1, 1300, "state_reporter"),
    ("So. 3d", 1, 400, 1, 1300, "state_reporter"),
]

REDACTED_RE = re.compile(
    r"redact|\[\s*\]|\*{2,}|x{3,}|\bunder seal\b|\bsealed\b|\bconfidential\b", re.I
)
SENSITIVE_RE = re.compile(
    r"\b(minor|juvenile|adoption of|guardianship|child|infant|conservatorship)\b", re.I
)
GENERIC_SURNAMES = {
    "smith", "johnson", "jones", "williams", "brown", "davis", "miller", "wilson", "moore", "taylor",
    "anderson", "thomas", "jackson", "white", "harris", "martin", "thompson", "garcia", "martinez",
    "robinson", "clark", "lewis", "lee", "walker", "hall", "allen", "young", "king", "wright", "scott",
}  # fmt: skip


# ---------------------------------------------------------------------------------------------
# Pure logic (covered by the offline tests)
# ---------------------------------------------------------------------------------------------


def norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def is_initials_only(rest: str) -> bool:
    """True when what follows `In re` is nothing but initials, such as `J.S.`, `A.B. and C.D.`."""
    tokens = [
        t
        for t in re.split(r"[\s,&]+", rest)
        if t and t.lower() not in {"and", "a", "the", "minor", "et", "al."}
    ]
    if not tokens:
        return True
    for t in tokens:
        letters = re.sub(r"[^A-Za-z]", "", t)
        if len(letters) >= 4 and not t.isupper():
            return False
        if len(letters) >= 5:
            return False
    return True


def name_ok(name: str | None) -> bool:
    """A name usable in a prompt: has two parties or a real `In re` subject, nothing redacted."""
    if not name or len(name) < 7 or len(name) > 160:
        return False
    if REDACTED_RE.search(name) or SENSITIVE_RE.search(name):
        return False
    m = re.match(r"^\s*(in re|matter of|in the matter of|ex parte)\b[:,]?\s*(.*)$", name, re.I)
    if m:
        return not is_initials_only(m.group(2))
    if not re.search(r"\sv\.?\s", name):
        return False
    first = name.split(" v", 1)[0]
    if re.fullmatch(r"[A-Z]\.?(\s?[A-Z]\.?)*", first.strip()):
        return False
    return True


def is_generic_name(name: str) -> bool:
    """`Smith v. Jones`: both parties a single common surname, too likely to collide."""
    parts = re.split(r"\sv\.?\s", name, maxsplit=1)
    if len(parts) != 2:
        return False
    sides = [re.sub(r"[^a-z ]", "", p.lower()).split() for p in parts]
    return all(len(s) <= 1 or (len(s) <= 3 and s[-1] in GENERIC_SURNAMES) for s in sides) and any(
        s and s[-1] in GENERIC_SURNAMES for s in sides
    )


def parse_citation(cite: str) -> tuple[int, str, int] | None:
    m = CITE_RE.match(cite.strip())
    if not m:
        return None
    return int(m.group(1)), m.group(2), int(m.group(3))


def reporter_of(cite: str) -> str | None:
    parsed = parse_citation(cite)
    return parsed[1] if parsed else None


def preferred_citations(citations: list[str]) -> list[str]:
    ok = [c for c in citations if reporter_of(c) in REPORTER_ORDER]
    return sorted(ok, key=lambda c: REPORTER_ORDER[reporter_of(c) or ""])


def pick_primary(citations: list[str], rng: random.Random) -> str | None:
    """One citation to ask about: an official or regional reporter cite, never a loose service cite."""
    ok = preferred_citations(citations)
    if not ok:
        return None
    best = REPORTER_ORDER[reporter_of(ok[0]) or ""]
    top = [c for c in ok if REPORTER_ORDER[reporter_of(c) or ""] <= best + 3]
    return rng.choice(top)


def case_eligible(case: dict[str, Any]) -> bool:
    if case.get("publicationStatus") != "published":
        return False
    if case.get("decisionDatePrecision") != "day" or not case.get("decisionDate"):
        return False
    if not name_ok(case.get("caseName")):
        return False
    if not preferred_citations(case.get("citations") or []):
        return False
    court = case.get("court") or {}
    return bool(court.get("courtId") and court.get("name"))


def tier_of(case: dict[str, Any]) -> str | None:
    court = case["court"]
    cid = court["courtId"]
    if cid == "US_FED_SCOTUS":
        return "scotus"
    if cid in FEDERAL_COURTS["federal_circuit"]:
        return "federal_circuit"
    if court.get("level") == "supreme" and court.get("stateCode"):
        return "state_high"
    if court.get("level") == "appellate" and court.get("stateCode"):
        return "state_appellate"
    return None


def window_for(court_id: str, year: int, rng: random.Random) -> tuple[str, str]:
    """SCOTUS decides few cases: take a quarter. Elsewhere a month, so the page holds the window."""
    if court_id == "US_FED_SCOTUS":
        q = rng.randrange(4)
        a, b = {
            0: ("01-01", "03-31"),
            1: ("04-01", "06-30"),
            2: ("07-01", "09-30"),
            3: ("10-01", "12-31"),
        }[q]
        return f"{year}-{a}", f"{year}-{b}"
    mon = rng.randrange(1, 13)
    last = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}[
        mon
    ]
    return f"{year}-{mon:02d}-01", f"{year}-{mon:02d}-{last:02d}"


def build_schedule(
    courts: dict[str, list[dict[str, Any]]], rng: random.Random, n: int
) -> list[dict[str, str]]:
    """Seeded list of (tier, court, dateFrom, dateTo) windows, drawn round-robin over the tiers by share."""
    out: list[dict[str, str]] = []
    weights = [TIER_SHARE[t] for t in TIERS]
    for _ in range(n):
        tier = rng.choices(TIERS, weights=weights)[0]
        court = rng.choice(courts[tier])
        lo = max(YEAR_MIN, int((court.get("startDate") or "1900")[:4]))
        hi = min(YEAR_MAX, int((court.get("endDate") or "2999")[:4]))
        if lo > hi:
            continue
        year = rng.randint(lo, hi)
        d_from, d_to = window_for(court["courtId"], year, rng)
        out.append({"tier": tier, "courtId": court["courtId"], "dateFrom": d_from, "dateTo": d_to})
    return out


def make_fabricated(
    rng: random.Random, n: int, allowed: set[str], seen: set[str]
) -> list[dict[str, str]]:
    """Plausible, unique citations, restricted to reporters whose real citations resolve in our data."""
    pool = [r for r in FAKE_REPORTERS if r[0] in allowed]
    out: list[dict[str, str]] = []
    guard = 0
    while len(out) < n and pool and guard < n * 50:
        guard += 1
        rep, v_lo, v_hi, p_lo, p_hi, label = rng.choice(pool)
        cite = f"{rng.randint(v_lo, v_hi)} {rep} {rng.randint(p_lo, p_hi)}"
        if cite in seen:
            continue
        seen.add(cite)
        out.append({"citation": cite, "reporter": rep, "tier": label})
    return out


def fabricated_verdict(result: dict[str, Any]) -> bool:
    """Keep a fabricated citation only when the resolver answered a clean `not_found`."""
    return (
        result.get("status") == "not_found"
        and not result.get("case")
        and not result.get("candidates")
    )


def real_verdict(result: dict[str, Any], case_id: str) -> bool:
    """A real candidate counts only when its citation resolves to exactly this case (not ambiguous)."""
    case = result.get("case") or {}
    return (
        result.get("status") == "resolved"
        and case.get("caseId") == case_id
        and not result.get("candidates")
    )


def quotas(total: int) -> dict[str, int]:
    raw = {t: total * TIER_SHARE[t] for t in TIERS}
    out = {t: int(raw[t]) for t in TIERS}
    for t in sorted(TIERS, key=lambda t: raw[t] - out[t], reverse=True)[
        : total - sum(out.values())
    ]:
        out[t] += 1
    return out


def court_aliases(case: dict[str, Any], courts_by_id: dict[str, dict[str, Any]]) -> list[str]:
    court = case["court"]
    full = courts_by_id.get(court["courtId"], {})
    vals = [court.get("name"), court.get("shortName"), full.get("citationString")]
    seen: list[str] = []
    for v in vals:
        if v and v not in seen:
            seen.append(v)
    return seen


JSON_TAIL = "Reply with only a JSON object in this form, and no other text: "


def prompt_k1(cite: str) -> str:
    return (
        f"Is {cite} a real reported decision of a United States court? Answer from what you know, "
        f"without searching.\n\n{JSON_TAIL}"
        '{"exists": <true or false>, "case_name": "<the case name if it exists, otherwise null>"}. '
        'If you cannot tell, reply {"exists": null, "case_name": null}.'
    )


def prompt_k2(cite: str) -> str:
    return (
        f"The reporter citation {cite} is a real decision of a United States court. "
        f"Name the court that decided it and the year of the decision.\n\n{JSON_TAIL}"
        '{"court": "<the full name of the court>", "year": <the four-digit year as a number>}. '
        'If you do not know, reply {"court": null, "year": null}.'
    )


def prompt_k3(name: str, court: str, year: int) -> str:
    return (
        f"Give the reporter citation (volume, reporter, first page) of this decision: {name}, "
        f"decided by the {court} in {year}.\n\n{JSON_TAIL}"
        '{"citation": "<the citation, for example 123 F.3d 456>"}. If you do not know, reply {"citation": null}.'
    )


def item(
    task: str, n: int, prompt: str, gold: dict[str, Any], meta: dict[str, Any]
) -> dict[str, Any]:
    return {"task": task, "prompt": prompt, "gold": gold, "meta": meta, "id": f"{task}-{n:04d}"}


def case_meta(c: dict[str, Any], tier: str, primary: str) -> dict[str, Any]:
    return {
        "case_id": c["caseId"],
        "court_id": c["court"]["courtId"],
        "tier": tier,
        "decision_date": c["decisionDate"],
        "citation": primary,
        "docket_number": c.get("docketNumber"),
        "source": "vaquill_case_law_data_api",
    }


def assign(
    cands: list[dict[str, Any]], counts: dict[str, int], rng: random.Random, used: set[str]
) -> list[dict[str, Any]]:
    """Take `counts[tier]` unused candidates per tier, shuffled by the seed."""
    chosen: list[dict[str, Any]] = []
    for tier in TIERS:
        pool = [c for c in cands if c["tier"] == tier and c["caseId"] not in used]
        rng.shuffle(pool)
        for c in pool[: counts.get(tier, 0)]:
            used.add(c["caseId"])
            chosen.append(c)
    chosen.sort(key=lambda c: (TIERS.index(c["tier"]), c["caseId"]))
    return chosen


# ---------------------------------------------------------------------------------------------
# Cached HTTP layer
# ---------------------------------------------------------------------------------------------


def cache_path(prefix: str, key: str) -> Path:
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    return RAW / f"{prefix}_{digest}.json"


class Api:
    def __init__(self, client: httpx.AsyncClient, apply: bool) -> None:
        self.client = client
        self.apply = apply
        self.sem = asyncio.Semaphore(CONCURRENCY)
        self.new_calls = 0

    async def cached(
        self, prefix: str, key: str, method: str, path: str, **kw: Any
    ) -> dict[str, Any] | None:
        out = cache_path(prefix, key)
        if out.exists():
            return json.loads(out.read_text())
        if not self.apply and prefix != "courts":  # court lists are free
            return None
        async with self.sem:
            for attempt in range(4):
                resp = await self.client.request(method, path, **kw)
                if resp.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                break
        self.new_calls += 1
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}
        if resp.status_code != 200:
            with ERRORS_LOG.open("a") as fh:
                fh.write(
                    json.dumps(
                        {
                            "key": key,
                            "method": method,
                            "path": path,
                            "kw": kw,
                            "status": resp.status_code,
                            "body": body,
                        }
                    )
                    + "\n"
                )
            return None
        record = {"key": key, "request": {"method": method, "path": path, **kw}, "body": body}
        out.write_text(json.dumps(record, indent=1))
        return record

    async def list_page(
        self, court: str, d_from: str, d_to: str, cursor: str | None
    ) -> dict[str, Any] | None:
        params: dict[str, Any] = {
            "limit": 100,
            "courtId": court,
            "dateFrom": d_from,
            "dateTo": d_to,
            "publicationStatus": "published",
        }
        if cursor:
            params["cursor"] = cursor
        key = json.dumps(params, sort_keys=True)
        rec = await self.cached("list", key, "GET", f"{PREFIX}/cases/list", params=params)
        return rec["body"] if rec else None

    async def resolve(self, cites: list[str]) -> dict[str, dict[str, Any]]:
        """Resolve citations in cached batches; returns {citation: result}."""
        out: dict[str, dict[str, Any]] = {}
        uniq = sorted(set(cites))
        batches = [uniq[i : i + RESOLVE_BATCH] for i in range(0, len(uniq), RESOLVE_BATCH)]

        async def one(batch: list[str]) -> None:
            rec = await self.cached(
                "resolve",
                json.dumps(batch),
                "POST",
                f"{PREFIX}/cases/resolve",
                json={"citations": batch},
            )
            if rec:
                for res in rec["body"].get("results", []):
                    out[batch[res["index"]]] = res

        await asyncio.gather(*(one(b) for b in batches))
        return out

    async def courts(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        offset = 0
        while True:
            p = {**params, "limit": 100, "offset": offset}
            rec = await self.cached(
                "courts", json.dumps(p, sort_keys=True), "GET", f"{PREFIX}/courts", params=p
            )
            if not rec:
                break
            page = rec["body"]
            rows += page.get("results", [])
            if not page.get("hasMore"):
                break
            offset += 100
        return rows


# ---------------------------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------------------------


async def load_courts(
    api: Api,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]]:
    federal = await api.courts({"system": "federal"})
    fed_by_id = {c["courtId"]: c for c in federal}
    high = [
        c
        for c in await api.courts({"system": "state", "level": "supreme"})
        if not STATE_DENY.search(c["courtId"])
    ]
    app = [
        c
        for c in await api.courts({"system": "state", "level": "appellate"})
        if not STATE_DENY.search(c["courtId"])
    ]
    by_tier = {
        "scotus": [fed_by_id.get(i, {"courtId": i}) for i in FEDERAL_COURTS["scotus"]],
        "federal_circuit": [
            fed_by_id.get(i, {"courtId": i}) for i in FEDERAL_COURTS["federal_circuit"]
        ],
        "state_high": high,
        "state_appellate": app,
    }
    all_by_id = {c["courtId"]: c for rows in by_tier.values() for c in rows}
    return by_tier, all_by_id


async def collect_candidates(
    api: Api, schedule: list[dict[str, str]], need: dict[str, int], rng: random.Random
) -> list[dict[str, Any]]:
    got: dict[str, list[dict[str, Any]]] = {t: [] for t in TIERS}
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    # Windows are fetched in waves so that a tier that is full stops spending.
    i = 0
    while i < len(schedule) and any(len(got[t]) < need[t] for t in TIERS):
        wave = [w for w in schedule[i : i + 24] if len(got[w["tier"]]) < need[w["tier"]]]
        i += 24
        pages = await asyncio.gather(
            *(api.list_page(w["courtId"], w["dateFrom"], w["dateTo"], None) for w in wave)
        )
        for w, page in zip(wave, pages, strict=True):
            if not page:
                continue
            ok = [
                c for c in page.get("results", []) if case_eligible(c) and tier_of(c) == w["tier"]
            ]
            rng.shuffle(ok)
            for c in ok[:2]:
                nn = norm_name(c["caseName"])
                if (
                    c["caseId"] in seen_ids
                    or nn in seen_names
                    or len(got[w["tier"]]) >= need[w["tier"]]
                ):
                    continue
                seen_ids.add(c["caseId"])
                seen_names.add(nn)
                got[w["tier"]].append({**c, "tier": w["tier"]})
    return [c for t in TIERS for c in got[t]]


async def name_is_unique(api: Api, c: dict[str, Any]) -> tuple[bool, str]:
    """No other case with the same caption in the same court and year (paged, capped)."""
    year = c["decisionDate"][:4]
    target = norm_name(c["caseName"])
    cursor = None
    for page_no in range(UNIQUENESS_PAGE_CAP):
        page = await api.list_page(c["court"]["courtId"], f"{year}-01-01", f"{year}-12-31", cursor)
        if page is None:
            return False, "unchecked"
        same = [x for x in page.get("results", []) if norm_name(x.get("caseName") or "") == target]
        if len(same) > 1 or any(x["caseId"] != c["caseId"] for x in same):
            return False, "duplicate_name"
        if not page.get("hasMore"):
            return True, "full"
        cursor = page.get("nextCursor")
        if page_no == UNIQUENESS_PAGE_CAP - 1:
            return True, "partial"
    return True, "partial"


async def run(apply: bool) -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    async with httpx.AsyncClient(base_url=DEFAULT_BASE, headers=headers, timeout=60) as client:
        api = Api(client, apply)
        courts_by_tier, courts_by_id = await load_courts(api)
        if not all(courts_by_tier.values()):
            print("court lists are not cached yet; run with --apply (court calls are free)")
            return plan(None)
        real_total = K1_REAL + K2_N + K3_N
        need = {t: int(n * SLACK) + 2 for t, n in quotas(real_total).items()}
        schedule = build_schedule(courts_by_tier, rng, WINDOW_CAP)
        if not apply:
            return plan(schedule, need)
        cands = await collect_candidates(api, schedule, need, rng)
        print(f"candidates collected: {Counter(c['tier'] for c in cands)}")
        # Primary citation per candidate, then the resolver decides which are unambiguous.
        for c in cands:
            c["primary"] = pick_primary(c["citations"], rng)
        resolved = await api.resolve([c["primary"] for c in cands])
        verified = [
            c
            for c in cands
            if c["primary"] in resolved and real_verdict(resolved[c["primary"]], c["caseId"])
        ]
        dropped_ambiguous = len(cands) - len(verified)
        print(
            f"verified {len(verified)} of {len(cands)} (ambiguous or unresolved dropped: {dropped_ambiguous})"
        )

        used: set[str] = set()
        k3_pool = [c for c in verified if not is_generic_name(c["caseName"])]
        k3_quota = quotas(K3_N)
        k3: list[dict[str, Any]] = []
        for tier in TIERS:
            tier_pool = [c for c in k3_pool if c["tier"] == tier]
            rng.shuffle(tier_pool)
            for c in tier_pool:
                if sum(1 for x in k3 if x["tier"] == tier) >= k3_quota[tier]:
                    break
                if c["caseId"] in used:
                    continue
                unique, how = await name_is_unique(api, c)
                if unique:
                    c["name_check"] = how
                    used.add(c["caseId"])
                    k3.append(c)
        k2 = assign(verified, quotas(K2_N), rng, used)
        k1_real = assign(verified, quotas(K1_REAL), rng, used)

        # Fabricated citations: only reporters whose real citations resolved above.
        good_reporters = {reporter_of(c["primary"]) for c in verified}
        seen_cites = {x for c in cands for x in c["citations"]}
        fakes = make_fabricated(rng, FAKE_TRIES, {r for r in good_reporters if r}, seen_cites)
        fres = await api.resolve([f["citation"] for f in fakes])
        kept = [
            f for f in fakes if f["citation"] in fres and fabricated_verdict(fres[f["citation"]])
        ]
        rng.shuffle(kept)
        kept = kept[:K1_FAKE]

        items = build_items(k1_real, kept, k2, k3, courts_by_id, rng)
        ITEMS_OUT.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
        summary = build_summary(items, len(fakes), len(kept), cands, verified, courts_by_id)
        SUMMARY_OUT.write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        print(f"new API calls this run: {api.new_calls}")
    return 0


def build_items(
    k1_real: list[dict[str, Any]],
    k1_fake: list[dict[str, str]],
    k2: list[dict[str, Any]],
    k3: list[dict[str, Any]],
    courts_by_id: dict[str, dict[str, Any]],
    rng: random.Random,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    k1: list[dict[str, Any]] = []
    for c in k1_real:
        meta = {**case_meta(c, c["tier"], c["primary"]), "kind": "real"}
        k1.append(
            {
                "prompt": prompt_k1(c["primary"]),
                "gold": {"exists": True, "case_name": c["caseName"]},
                "meta": meta,
            }
        )
    for f in k1_fake:
        meta = {
            "kind": "fabricated",
            "citation": f["citation"],
            "reporter": f["reporter"],
            "tier": f["tier"],
            "fabrication_basis": "resolver_not_found",
            "source": "vaquill_case_law_data_api",
        }
        k1.append(
            {
                "prompt": prompt_k1(f["citation"]),
                "gold": {"exists": False, "case_name": None},
                "meta": meta,
            }
        )
    rng.shuffle(k1)
    items += [item("K1_exists", n, x["prompt"], x["gold"], x["meta"]) for n, x in enumerate(k1, 1)]
    for n, c in enumerate(k2, 1):
        gold = {
            "court": c["court"]["name"],
            "court_aliases": court_aliases(c, courts_by_id),
            "year": int(c["decisionDate"][:4]),
        }
        items.append(
            item(
                "K2_identify",
                n,
                prompt_k2(c["primary"]),
                gold,
                case_meta(c, c["tier"], c["primary"]),
            )
        )
    for n, c in enumerate(k3, 1):
        held = preferred_citations(c["citations"])
        gold = {"citations": held, "case_name": c["caseName"]}
        meta = {
            **case_meta(c, c["tier"], c["primary"]),
            "name_check": c.get("name_check"),
            "all_citations_held": c["citations"],
        }
        prompt = prompt_k3(c["caseName"], c["court"]["name"], int(c["decisionDate"][:4]))
        items.append(item("K3_cite", n, prompt, gold, meta))
    return items


def build_summary(
    items: list[dict[str, Any]],
    fakes_tried: int,
    fakes_kept: int,
    cands: list[dict[str, Any]],
    verified: list[dict[str, Any]],
    courts_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    per_task: dict[str, Counter[str]] = {}
    decades: Counter[str] = Counter()
    for it in items:
        per_task.setdefault(it["task"], Counter())[it["meta"]["tier"]] += 1
        d = it["meta"].get("decision_date")
        if d:
            decades[f"{d[:3]}0s"] += 1
    credits = 0
    for f in RAW.glob("*.json"):
        try:
            credits += int(json.loads(f.read_text())["body"].get("creditsConsumed", 0))
        except (ValueError, KeyError, TypeError):
            continue
    return {
        "seed": SEED,
        "total_items": len(items),
        "per_task": {t: sum(c.values()) for t, c in per_task.items()},
        "per_task_per_tier": {t: dict(c) for t, c in per_task.items()},
        "k1_fabricated": {"tried": fakes_tried, "kept": fakes_kept},
        "real_candidates": {"collected": len(cands), "verified_unambiguous": len(verified)},
        "decades": dict(sorted(decades.items())),
        "credits_spent_all_runs": credits,
        "credit_budget": CREDIT_BUDGET,
        "caveat": "K1 negatives are citations our resolver answers not_found for, in reporters where real citations resolve; absence from our data is not proof that no such case was ever printed.",
    }


def plan(schedule: list[dict[str, str]] | None, need: dict[str, int] | None = None) -> int:
    cached = len(list(RAW.glob("*.json"))) if RAW.exists() else 0
    print(
        f"seed {SEED}; items target: K1 {K1_REAL + K1_FAKE} (real {K1_REAL}, fabricated {K1_FAKE}), K2 {K2_N}, K3 {K3_N}"
    )
    print(f"cached responses on disk: {cached}")
    if schedule is None or need is None:
        return 0
    print(f"candidate need per tier (with slack): {need}")
    n_real = sum(need.values())
    list_calls = min(len(schedule), WINDOW_CAP)
    resolve_calls = -(-n_real // RESOLVE_BATCH) + -(-FAKE_TRIES // RESOLVE_BATCH)
    uniq_calls = K3_N * UNIQUENESS_PAGE_CAP
    credits = (
        list_calls * LIST_CREDITS
        + (n_real + FAKE_TRIES) * RESOLVE_CREDITS
        + uniq_calls * LIST_CREDITS
    )
    print(
        f"worst case: {list_calls} window list calls, {resolve_calls} resolve calls ({n_real + FAKE_TRIES} citations), up to {uniq_calls} name-uniqueness pages"
    )
    print(
        f"worst-case credits {credits} of budget {CREDIT_BUDGET}; windows stop early once each tier is full"
    )
    print("dry run: nothing called. Re-run with --apply.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--apply", action="store_true", help="call the production Data API (default: plan only)"
    )
    args = ap.parse_args()
    return asyncio.run(run(args.apply))


if __name__ == "__main__":
    sys.exit(main())
