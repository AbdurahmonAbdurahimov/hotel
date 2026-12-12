"""P12c Step 5: version vectors for detecting stale writes and concurrent edit clashes."""
from __future__ import annotations

from collections.abc import Mapping
from enum import Enum

MACHINE = "A"


class Comparison(Enum):
    SAME = "same"
    OLDER = "older"
    NEWER = "newer"
    CLASH = "clash"


def compare(based_on: Mapping[str, int], stored: Mapping[str, int]) -> Comparison:
    """Compares what an edit was based on against the version currently stored."""
    keys = set(based_on) | set(stored)
    based_has_more = any(based_on.get(key, 0) > stored.get(key, 0) for key in keys)
    stored_has_more = any(stored.get(key, 0) > based_on.get(key, 0) for key in keys)
    if not based_has_more and not stored_has_more:
        return Comparison.SAME
    if based_has_more and stored_has_more:
        return Comparison.CLASH
    if stored_has_more:
        return Comparison.OLDER
    return Comparison.NEWER


def advance(
    based_on: Mapping[str, int],
    stored: Mapping[str, int],
    machine: str = MACHINE,
) -> dict[str, int]:
    """Merges the two vectors element-wise and increments this machine's counter."""
    keys = set(based_on) | set(stored) | {machine}
    merged = {key: max(based_on.get(key, 0), stored.get(key, 0)) for key in keys}
    merged[machine] = merged.get(machine, 0) + 1
    return {key: merged[key] for key in sorted(merged) if merged[key] > 0}
