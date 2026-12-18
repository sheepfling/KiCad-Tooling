"""Evaluate project-authored native thermal-via dimension limits."""

from __future__ import annotations

from typing import Literal

DimensionFailure = Literal[
    "VIA_INVALID_ANNULAR_GEOMETRY",
    "VIA_DIAMETER_BELOW_MINIMUM",
    "VIA_DRILL_BELOW_MINIMUM",
    "VIA_DRILL_ABOVE_MAXIMUM",
    "VIA_ANNULAR_RING_BELOW_MINIMUM",
]


def thermal_via_dimension_failure(
    diameter_nm: int | None,
    drill_nm: int | None,
    *,
    minimum_diameter_um: int | None,
    minimum_drill_um: int | None,
    maximum_drill_um: int | None = None,
    minimum_annular_ring_um: int | None,
) -> DimensionFailure | None:
    """Compare nominal dimensions with inclusive authored limits."""
    if diameter_nm is not None and drill_nm is not None and drill_nm >= diameter_nm:
        return "VIA_INVALID_ANNULAR_GEOMETRY"
    if minimum_diameter_um is not None:
        if diameter_nm is None:
            raise ValueError("Thermal-via diameter evidence is required")
        if diameter_nm < minimum_diameter_um * 1000:
            return "VIA_DIAMETER_BELOW_MINIMUM"
    if minimum_drill_um is not None:
        if drill_nm is None:
            raise ValueError("Thermal-via drill evidence is required")
        if drill_nm < minimum_drill_um * 1000:
            return "VIA_DRILL_BELOW_MINIMUM"
    if maximum_drill_um is not None:
        if drill_nm is None:
            raise ValueError("Thermal-via drill evidence is required")
        if drill_nm > maximum_drill_um * 1000:
            return "VIA_DRILL_ABOVE_MAXIMUM"
    if minimum_annular_ring_um is not None:
        if diameter_nm is None or drill_nm is None:
            raise ValueError("Thermal-via annular-ring evidence is required")
        if diameter_nm - drill_nm < 2 * minimum_annular_ring_um * 1000:
            return "VIA_ANNULAR_RING_BELOW_MINIMUM"
    return None
