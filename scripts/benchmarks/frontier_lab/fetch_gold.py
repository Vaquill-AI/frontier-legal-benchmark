"""Stage 2 of the frontier-lab legal benchmark: fetch the SERVED section and body for each candidate.

Gold text must be the text our API serves (`/section/{act_id}/body`), not the stored payload,
because that is what a reader checking our verdicts will see. Each candidate costs two calls
to the production Data API: section metadata (2 credits) and body (6 credits).

Dry run by default: prints the call count and credits and exits. `--apply` makes the calls.
Responses are cached one file per act_id under `build/gold_raw/`, so a rerun only fetches what
is missing and a crash loses nothing.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.fetch_gold            # plan only
    .venv/bin/python -m scripts.benchmarks.frontier_lab.fetch_gold --apply    # call production
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os

import httpx
from dotenv import dotenv_values

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.paths import BUILD, REPO

RAW = BUILD / "gold_raw"
DEFAULT_BASE = "https://api.vaquill.ai"
PREFIX = "/api/v1/us/statutes"
CREDITS_PER_CANDIDATE = 2 + 6


def api_key() -> str:
    # The environment first, then the repo .env; absent from both is a hard stop.
    key = os.environ.get("VAQUILL_API_KEY")
    if not key:
        key = dotenv_values(REPO / ".env").get("VAQUILL_API_KEY")
    if not key:
        raise SystemExit("VAQUILL_API_KEY is not set")
    return key


async def fetch_one(client: httpx.AsyncClient, act_id: str, sem: asyncio.Semaphore) -> str:
    out = RAW / f"{act_id}.json"
    if out.exists():
        return "cached"
    async with sem:
        record: dict = {"act_id": act_id}
        for name, path in (
            ("section", f"{PREFIX}/section/{act_id}"),
            ("body", f"{PREFIX}/section/{act_id}/body"),
        ):
            resp = await client.get(path)
            record[f"{name}_status"] = resp.status_code
            try:
                record[name] = resp.json()
            except ValueError:
                record[name] = {"_non_json": resp.text[:500]}
            if name == "section" and resp.status_code != 200:
                break  # no body call for a section that does not answer
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False))
        tmp.replace(out)
        return f"{record.get('section_status')}/{record.get('body_status', '-')}"


async def run(base: str, act_ids: list[str], concurrency: int) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    async with httpx.AsyncClient(base_url=base, headers=headers, timeout=60) as client:
        results = await asyncio.gather(*(fetch_one(client, a, sem) for a in act_ids))
    tally: dict[str, int] = {}
    for r in results:
        tally[r] = tally.get(r, 0) + 1
    print(json.dumps(tally, indent=2, sort_keys=True))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="call production (default: plan only)")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--limit", type=int, default=None, help="first N candidates only")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--candidates", default="candidates.jsonl", help="file under build/")
    args = ap.parse_args()

    cands = [json.loads(line) for line in open(BUILD / args.candidates, encoding="utf-8")]
    act_ids = [c["act_id"] for c in cands][: args.limit]
    todo = [a for a in act_ids if not (RAW / f"{a}.json").exists()]
    print(
        f"{len(act_ids)} candidates, {len(todo)} not cached: "
        f"up to {2 * len(todo)} calls, up to {CREDITS_PER_CANDIDATE * len(todo)} credits "
        f"against {args.base_url}"
    )
    if not args.apply:
        print("plan only; pass --apply to make the calls")
        return
    asyncio.run(run(args.base_url, todo, args.concurrency))


if __name__ == "__main__":
    main()
