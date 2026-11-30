"""Stage 3b: check every fabricated citation against our resolver before it becomes an item.

`make_items` writes `build/fab_candidates.jsonl`: citations built from a number inside a real
numbering gap (our corpus holds `200.690` and then `200.700`, so `200.695` is the candidate).
A candidate becomes a "does not exist" item only when our resolver does NOT resolve it,
whatever the reason, so a fake that lands on some other real section is thrown away.

Passing this check is necessary, not sufficient: our corpus can miss a section the publisher
has. Every surviving item is listed in `build/hand_check_fabricated.csv` for a human check
against the official publisher before the set is frozen.

Uses the batch form of the resolve route, `POST /api/v1/us/statutes/resolve`, up to 50
citations per call at 2 credits per citation. Cached per citation under `build/fab_resolve/`.
Dry run by default.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.verify_fabricated --apply
"""

from __future__ import annotations

import argparse
import json

import httpx

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.fetch_gold import BUILD, DEFAULT_BASE, PREFIX, api_key

OUT = BUILD / "fab_resolve"
BATCH = 50
CREDITS_PER_CITATION = 2


def _keep(item: dict) -> dict:
    section = item.get("section") or {}
    return {
        "resolved": item.get("resolved"),
        "match_level": item.get("matchLevel"),
        "miss_reason": item.get("missReason"),
        "miss_reason_hint": item.get("missReasonHint"),
        "matched_corpus": item.get("matchedCorpus"),
        "resolved_act_id": section.get("actId"),
        "resolved_citation": section.get("citation"),
        "candidates": [c.get("actId") for c in item.get("candidates") or [] if isinstance(c, dict)],
    }


def run(base: str, todo: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    tally: dict[str, int] = {}
    with httpx.Client(base_url=base, headers=headers, timeout=120) as client:
        for start in range(0, len(todo), BATCH):
            chunk = todo[start : start + BATCH]
            resp = client.post(
                f"{PREFIX}/resolve", json={"citations": [c["fake_citation"] for c in chunk]}
            )
            if resp.status_code != 200:
                print(f"batch at {start}: HTTP {resp.status_code} {resp.text[:300]}")
                tally[f"http_{resp.status_code}"] = tally.get(f"http_{resp.status_code}", 0) + 1
                continue
            results = resp.json().get("results") or []
            if len(results) != len(chunk):
                raise SystemExit(f"batch at {start}: sent {len(chunk)}, got {len(results)} results")
            for cand, item in zip(chunk, results, strict=True):
                if item.get("inputCitation") != cand["fake_citation"]:
                    raise SystemExit(
                        f"result order mismatch: {item.get('inputCitation')!r} "
                        f"vs {cand['fake_citation']!r}"
                    )
                rec = {"status": 200, "citation": cand["fake_citation"], **_keep(item)}
                (OUT / f"{cand['key']}.json").write_text(json.dumps(rec, ensure_ascii=False))
                verdict = "resolved" if rec["resolved"] else f"unresolved:{rec['miss_reason']}"
                tally[verdict] = tally.get(verdict, 0) + 1
    print(json.dumps(tally, indent=2, sort_keys=True))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    args = ap.parse_args()
    cands = [
        json.loads(line)
        for line in (BUILD / "fab_candidates.jsonl").read_text().splitlines()
        if line
    ]
    todo = [c for c in cands if not (OUT / f"{c['key']}.json").exists()]
    print(
        f"{len(cands)} candidates, {len(todo)} not checked: "
        f"{-(-len(todo) // BATCH)} calls, {CREDITS_PER_CITATION * len(todo)} credits"
    )
    if not args.apply or not todo:
        if not args.apply:
            print("plan only; pass --apply to make the calls")
        return
    run(args.base_url, todo)


if __name__ == "__main__":
    main()
