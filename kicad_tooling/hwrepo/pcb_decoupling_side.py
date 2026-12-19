"""Validate same-side decoupling placement against native footprint evidence."""

from .pcb_connectivity_observations import PcbFootprintPlacementObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def decoupling_placement_side(
    footprints: dict[str, PcbFootprintPlacementObservation],
    reference: str,
    expected_footprint: str,
) -> str | None:
    """Return a side only for a fitted, matching native footprint."""
    item = footprints.get(reference.casefold())
    if item is None or item.dnp or item.footprint != expected_footprint:
        return None
    return item.side


def decoupling_same_side_issues(
    snapshot: PcbConnectivitySnapshot, ic: str, ic_footprint: str, cap: str, cap_footprint: str
) -> tuple[str, ...]:
    """Require matching native placement sides for the mapped IC and capacitor."""
    footprints = {item.reference.casefold(): item for item in snapshot.footprints}
    ic_side = decoupling_placement_side(footprints, ic, ic_footprint)
    cap_side = decoupling_placement_side(footprints, cap, cap_footprint)
    if ic_side is None or cap_side is None:
        return ("Same-side placement requires matching fitted native footprint evidence",)
    if ic_side != cap_side:
        return (f"{cap} is on {cap_side}; {ic} is on {ic_side}",)
    return ()
