"""Pick the items of a cost pilot: N per tier, drawn at random with a fixed seed.

The first N of a tier are not a sample of it: the Opus t3ext pilot took the head of the set and read the
per-item cost 1.85x low (docs/budget.md)."""
from __future__ import annotations
import random

SEED = 20261228


def draw(items: list[dict], n: int, seed: int = SEED) -> list[dict]:
    """N items of each tier (all of them if the tier is smaller), in the set's own order."""
    keep = set()
    for tier in ("T1", "T2", "T3"):
        ids = sorted(it["id"] for it in items if it["tier"] == tier)
        keep |= set(random.Random(f"{seed}-{tier}").sample(ids, min(n, len(ids))))
    return [it for it in items if it["id"] in keep]
