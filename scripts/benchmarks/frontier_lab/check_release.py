"""Stage 2c: record what the public corpus release would do with each fetched section.

The benchmark is published, so it may carry only text the open release (`export_snapshot`)
may carry. Two of the release's row gates read stored fields a served section does not show:
`is_snapshot` (third-party snapshot rows) and the raw `source_url` (licensed hosts and vendor
platforms; the API blanks those links). This reads both from Qdrant for every section in
`build/gold_raw/` and `build/neighbors_raw/`, one filtered scroll per act_id, payload fields
only, and caches them in `build/release_check.json`. Reads only. `make_items` applies the
gates offline.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.check_release
"""

from __future__ import annotations

import asyncio
import json

from app.core.statute_provenance import ALL_LINK_FIELDS
from scripts.benchmarks.frontier_lab.make_items import BUILD, NEIGHBORS, RAW

OUT = BUILD / "release_check.json"


def act_ids() -> list[str]:
    ids = {p.stem for p in RAW.glob("*.json")}
    for p in NEIGHBORS.glob("*.json"):
        rec = json.loads(p.read_text())
        if rec.get("neighbor_act_id"):
            ids.add(rec["neighbor_act_id"])
    return sorted(ids)


async def run(todo: list[str], done: dict) -> None:
    from app.integrations.statutes_us_qdrant import (
        COLLECTION_NAME,
        build_filter,
        get_statutes_us_client,
    )

    client = (await get_statutes_us_client()).client
    sem = asyncio.Semaphore(3)

    async def one(act_id: str) -> None:
        async with sem:
            res = await client.scroll(
                collection_name=COLLECTION_NAME,
                scroll_filter=build_filter(act_id=act_id),
                limit=64,
                with_payload=["is_snapshot", *ALL_LINK_FIELDS],
                with_vectors=False,
            )
        points = res[0] if isinstance(res, tuple) else res
        payloads = [p.payload or {} for p in points]
        done[act_id] = {
            "points": len(payloads),
            "is_snapshot": any(pl.get("is_snapshot") is True for pl in payloads),
            # The release gates `source_url`; every other link field is kept so a vendor link
            # parked in a mirror field is still seen.
            "source_urls": sorted({pl["source_url"] for pl in payloads if pl.get("source_url")}),
            "other_urls": sorted(
                {
                    pl[f]
                    for pl in payloads
                    for f in ALL_LINK_FIELDS
                    if f != "source_url" and isinstance(pl.get(f), str) and pl.get(f)
                }
            ),
        }

    for i in range(0, len(todo), 200):
        await asyncio.gather(*(one(a) for a in todo[i : i + 200]))
        OUT.write_text(json.dumps(done, indent=0, sort_keys=True))
        print(f"{min(i + 200, len(todo))}/{len(todo)}")


def main() -> None:
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [a for a in act_ids() if a not in done]
    print(f"{len(done)} cached, {len(todo)} to read")
    if todo:
        asyncio.run(run(todo, done))


if __name__ == "__main__":
    main()
