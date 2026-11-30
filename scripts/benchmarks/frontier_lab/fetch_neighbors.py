"""Stage 2b: fetch the adjacent section for each A5 (citation verification) section.

A false A5 pair quotes the section next door, the realistic citation error. For each act_id in
`build/neighbor_pool.txt` (written by `make_items`, tab-separated: the A5 sections, marked
`body`, plus the sections that seed fabricated citations, marked `nobody`, which only need the
neighbouring section numbers), this calls `/section/{act_id}/related?limit=1` (2 credits)
and the body of the next section, else the previous one (6 credits; reused from an older
cache entry when the chosen section is the same). Cached per act_id under
`build/neighbors_raw/`. Dry run by default.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.fetch_neighbors --apply
"""

from __future__ import annotations

import argparse
import asyncio
import json

import httpx

from app.tests.e2e.external.config import USER_AGENT
from scripts.benchmarks.frontier_lab.fetch_gold import BUILD, DEFAULT_BASE, PREFIX, api_key

OUT = BUILD / "neighbors_raw"


RELATED_LIMIT = 1


def _nearest(side, which: str) -> dict | None:
    """The section right next door. Each side is in statutory order, so the nearest
    previous section is the LAST item and the nearest next section is the FIRST."""
    if isinstance(side, list):
        if not side:
            return None
        return side[-1] if which == "previous" else side[0]
    return side or None


def _is_current(path) -> bool:
    return path.exists() and json.loads(path.read_text()).get("related_limit") == RELATED_LIMIT


async def fetch_one(
    client: httpx.AsyncClient, act_id: str, needs_body: bool, sem: asyncio.Semaphore
) -> str:
    out = OUT / f"{act_id}.json"
    if _is_current(out):
        return "cached"
    old = json.loads(out.read_text()) if out.exists() else {}
    async with sem:
        rec: dict = {"act_id": act_id, "related_limit": RELATED_LIMIT}
        resp = await client.get(
            f"{PREFIX}/section/{act_id}/related", params={"limit": RELATED_LIMIT}
        )
        rec["related_status"] = resp.status_code
        data = resp.json() if resp.status_code == 200 else {}
        for side in ("previous", "next"):
            n = _nearest(data.get(side), side)
            rec[side] = {k: n.get(k) for k in ("actId", "citation", "sectionNumber")} if n else None
        neighbor = _nearest(data.get("next"), "next") or _nearest(data.get("previous"), "previous")
        if neighbor and neighbor.get("actId"):
            rec["neighbor_act_id"] = neighbor["actId"]
            rec["neighbor_citation"] = neighbor.get("citation")
            rec["neighbor_section_number"] = neighbor.get("sectionNumber")
            if old.get("neighbor_act_id") == neighbor["actId"] and old.get("body_status") == 200:
                rec["body_status"], rec["body"] = 200, old["body"]  # same section, body reused
            elif not needs_body:
                rec["body_status"] = "skipped"
            else:
                body = await client.get(f"{PREFIX}/section/{neighbor['actId']}/body")
                rec["body_status"] = body.status_code
                rec["body"] = body.json() if body.status_code == 200 else None
        else:
            rec["related_keys"] = sorted(data)[:20]
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False))
        tmp.replace(out)
        return f"{rec['related_status']}/{rec.get('body_status', 'no_neighbor')}"


async def run(base: str, todo: list[tuple[str, bool]], concurrency: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    headers = {"Authorization": f"Bearer {api_key()}", "User-Agent": USER_AGENT}
    async with httpx.AsyncClient(base_url=base, headers=headers, timeout=60) as client:
        results = await asyncio.gather(*(fetch_one(client, a, b, sem) for a, b in todo))
    tally: dict[str, int] = {}
    for r in results:
        tally[r] = tally.get(r, 0) + 1
    print(json.dumps(tally, indent=2, sort_keys=True))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--concurrency", type=int, default=3)
    args = ap.parse_args()
    pool = [
        (act_id, need == "body")
        for act_id, need in (
            line.split("\t")
            for line in (BUILD / "neighbor_pool.txt").read_text().splitlines()
            if line
        )
    ]
    todo = [(a, b) for a, b in pool if not _is_current(OUT / f"{a}.json")]
    n_body = sum(1 for _, b in todo if b)
    print(
        f"{len(pool)} sections, {len(todo)} not cached ({n_body} need a body): "
        f"up to {len(todo) + n_body} calls, up to {2 * len(todo) + 6 * n_body} credits"
    )
    if not args.apply:
        print("plan only; pass --apply to make the calls")
        return
    asyncio.run(run(args.base_url, todo, args.concurrency))


if __name__ == "__main__":
    main()
