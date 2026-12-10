"""Match native electrical contacts to exact plated Excellon drill hits."""

from __future__ import annotations

from math import hypot

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_excellon import PlatedDrillEvidence

DRILL_MATCH_TOLERANCE_MM = 0.003


def matching_plated_drill_hits(
    x_mm: float,
    y_mm: float,
    expected_function: tuple[str, ...],
    drills: tuple[PlatedDrillEvidence, ...],
) -> tuple[tuple[int, int], ...]:
    """Return all exact-function Excellon hits within the fixed coordinate tolerance."""
    return tuple(
        (drill_index, hit_index)
        for drill_index, drill in enumerate(drills)
        if drill.file_function == expected_function
        for hit_index, hit in enumerate(drill.hits)
        if hypot(hit.x_mm - x_mm, hit.y_mm - y_mm) <= DRILL_MATCH_TOLERANCE_MM
    )


def unique_plated_drill_hit(
    x_mm: float,
    y_mm: float,
    expected_function: tuple[str, ...],
    drills: tuple[PlatedDrillEvidence, ...],
    claimed: set[tuple[int, int]],
    *,
    ambiguous_message: str,
) -> tuple[int, int] | None:
    """Claim one unambiguous plated hit, or reject reused/duplicated evidence."""
    matches = matching_plated_drill_hits(x_mm, y_mm, expected_function, drills)
    if len(matches) > 1 or (matches and matches[0] in claimed):
        raise IncompleteGerberEvidence(ambiguous_message)
    if not matches:
        return None
    claimed.add(matches[0])
    return matches[0]
