"""Reconcile zone requirements that depend on explicit native modes."""

from .pcb_zone_island_area_models import PcbZoneIslandAreaMap
from .pcb_zone_island_removal_models import PcbZoneIslandRemovalMap


def validate_zone_island_mode_consistency(
    areas: PcbZoneIslandAreaMap | None, modes: PcbZoneIslandRemovalMap | None
) -> None:
    """An area threshold cannot be enforced by always/never removal."""
    if areas is None or modes is None:
        return
    by_zone = {item.zone_uuid.casefold(): item.mode for item in modes.requirements}
    for area in areas.requirements:
        mode = by_zone.get(area.zone_uuid.casefold())
        if mode is not None and mode != "area":
            raise ValueError(f"Zone {area.zone_uuid} requires area-mode island removal")
