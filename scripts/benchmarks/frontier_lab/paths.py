"""Where a build lives and which seed it uses, from the environment.

`FRONTIER_BUILD` names the build directory: a path, or a bare name under
`docs/benchmarks/frontier-lab-legal-benchmark/`. Unset, it is `build/`, the frozen round 1,
so a script without the variable behaves exactly as before. `FRONTIER_SEED` overrides the
draw seed (round 1 is 20261114). `IS_ROUND2` switches on the round-2 quotas and the per-
jurisdiction floor, and is true for any build other than the frozen `build/`.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BENCH = REPO / "docs" / "benchmarks" / "frontier-lab-legal-benchmark"
ROUND1_SEED = 20261114


def _build_dir() -> Path:
    raw = os.environ.get("FRONTIER_BUILD")
    if not raw:
        return BENCH / "build"
    p = Path(raw)
    return p if p.is_absolute() else BENCH / p


BUILD = _build_dir()
SEED = int(os.environ.get("FRONTIER_SEED") or ROUND1_SEED)
IS_ROUND2 = BUILD.resolve() != (BENCH / "build").resolve()
