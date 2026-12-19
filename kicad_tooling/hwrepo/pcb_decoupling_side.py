"""Validate same-side decoupling placement against native footprint evidence."""

from typing import Literal

from .pcb_connectivity_observations import PcbFootprintPlacementObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot

PlacementSide = Literal["F.Cu", "B.Cu"]


def decoupling_placement_side(
    footprints: dict[str, PcbFootprintPlacementObservation],
    reference: str,
    expected_footprint: str,
) -> PlacementSide | None:
    """Return a side only for a fitted, matching native footprint."""
    item = footprints.get(reference.casefold())
    if item is None or item.dnp or item.footprint != expected_footprint:
        return None
    return item.side


def decoupling_placement_sides(
    snapshot: PcbConnectivitySnapshot, ic: str, ic_footprint: str, cap: str, cap_footprint: str
) -> tuple[PlacementSide | None, PlacementSide | None]:
    """Read matching fitted native placement sides for the mapped endpoints."""
    footprints = {item.reference.casefold(): item for item in snapshot.footprints}
    return (
        decoupling_placement_side(footprints, ic, ic_footprint),
        decoupling_placement_side(footprints, cap, cap_footprint),
    )


def decoupling_same_side_issues(
    ic: str, cap: str, ic_side: PlacementSide | None, cap_side: PlacementSide | None
) -> tuple[str, ...]:
    """Require matching native placement sides for the mapped IC and capacitor."""
    if ic_side is None or cap_side is None:
        return ("Same-side placement requires matching fitted native footprint evidence",)
    if ic_side != cap_side:
        return (f"{cap} is on {cap_side}; {ic} is on {ic_side}",)
    return ()
