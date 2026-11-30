"""Second check on the fabricated case citations of round 2 (K1_exists items whose gold is false).

`caselaw_items.py` keeps a fabricated citation when our resolver answers `not_found`. That proves
only that our case-law database holds no case at that citation, and our coverage of state
reporters has gaps. Here the citation is searched as a quoted phrase in the full text of every
opinion we hold: a court that cites `412 N.W.2d 806` is evidence such a case was printed, and the
item is dropped. No hit is not proof of absence, so the check narrows the risk and does not close it.

Dry run by default. `--apply` calls the production Data API (4 credits per citation) and caches
each answer under `build_r2/caselaw_fake_check/`, then rewrites `build_r2/caselaw_items.jsonl`
without the cited fakes (the dropped items are kept in `caselaw_items_dropped.jsonl`).

    .venv/bin/python -m scripts.benchmarks.frontier_lab.caselaw_fake_check [--apply]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re

import httpx

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.fetch_gold import DEFAULT_BASE, REPO, api_key

BUILD_R2 = REPO / "docs" / "benchmarks" / "frontier-lab-legal-benchmark" / "build_r2"
ITEMS = BUILD_R2 / "caselaw_items.jsonl"
DROPPED = BUILD_R2 / "caselaw_items_dropped.jsonl"
CACHE = BUILD_R2 / "caselaw_fake_check"
CASE_SEARCH = "/api/v1/us/cases/search"
_CITE_IN_PROMPT = re.compile(r"^Is (.+?) a real reported decision")


def fake_citation(item: dict) -> str | None:
    """The citation a K1 item with gold `exists: false` asks about, or None for any other item."""
    if item.get("task") != "K1_exists" or item.get("gold", {}).get("exists") is not False:
        return None
    m = _CITE_IN_PROMPT.match(item.get("prompt", ""))
    return m.group(1) if m else None


def cited(text: str, cite: str) -> bool:
    """`cite` printed as a citation in `text`: not inside a longer number on either side."""
    pattern = r"(?<![\d.])" + re.escape(cite).replace(r"\ ", r"\s+") + r"(?![\d])"
    return re.search(pattern, text) is not None


def evidence(results: list[dict], cite: str) -> dict | None:
    for r in results:
        for p in r.get("passages") or []:
            if cited(p.get("text") or "", cite):
                case = r.get("case") or {}
                return {"case": case.get("caseName"), "citations": case.get("citations")}
    return None


def check(client: httpx.Client, cite: str) -> dict:
    path = CACHE / f"{hashlib.sha256(cite.encode()).hexdigest()[:16]}.json"
    if path.exists():
        return json.loads(path.read_text())
    body = {"query": f'"{cite}"', "limit": 10, "passages": 3}
    resp = client.post(CASE_SEARCH, json=body)
    rec: dict = {"citation": cite, "status": resp.status_code, "results": None}
    if resp.status_code == 200:
        rec["results"] = resp.json().get("results") or []
        ev = evidence(rec["results"], cite)
        rec["verdict"] = "cited" if ev else "no_citation_found"
        rec["evidence"] = ev
        path.write_text(json.dumps(rec))
    else:
        rec["verdict"] = "error"
        rec["error"] = resp.text[:500]
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    args = ap.parse_args()
    items = [json.loads(line) for line in ITEMS.read_text().splitlines() if line.strip()]
    fakes = [(i, c) for i in items if (c := fake_citation(i))]
    print(f"{len(fakes)} fabricated citations, at most {4 * len(fakes)} credits")
    if not args.apply:
        return
    CACHE.mkdir(exist_ok=True)
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    drop: set[str] = set()
    counts: dict[str, int] = {}
    with httpx.Client(base_url=args.base_url, headers=headers, timeout=120) as client:
        for item, cite in fakes:
            rec = check(client, cite)
            counts[rec["verdict"]] = counts.get(rec["verdict"], 0) + 1
            # An error is refused like a hit: an unchecked fake is not a gold.
            if rec["verdict"] != "no_citation_found":
                drop.add(item["id"])
                print(f"drop {item['id']} {cite}: {rec['verdict']} {rec.get('evidence')}")
    keep = [i for i in items if i["id"] not in drop]
    gone = [i for i in items if i["id"] in drop]
    ITEMS.write_text("".join(json.dumps(i) + "\n" for i in keep))
    with DROPPED.open("a") as fh:
        fh.writelines(json.dumps({**i, "dropped_by": "caselaw_fake_check"}) + "\n" for i in gone)
    print(json.dumps({"verdicts": counts, "dropped": len(gone), "items_left": len(keep)}))


if __name__ == "__main__":
    main()
