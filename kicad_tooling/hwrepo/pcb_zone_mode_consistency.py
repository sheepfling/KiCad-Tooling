"""Reconcile zone requirements that depend on explicit native modes."""

from .pcb_zone_island_area_models import PcbZoneIslandAreaMap
from .pcb_zone_island_removal_models import PcbZoneIslandRemovalMap
from .pcb_zone_pad_connection_models import PcbZonePadConnectionMap
from .pcb_zone_thermal_gap_models import PcbZoneThermalGapMap
from .pcb_zone_thermal_width_models import PcbZoneThermalWidthMap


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


def validate_zone_thermal_mode_consistency(
    connections: PcbZonePadConnectionMap | None,
    gaps: PcbZoneThermalGapMap | None,
    widths: PcbZoneThermalWidthMap | None,
) -> None:
    """Reject thermal geometry requirements on explicitly nonthermal zones."""
    if connections is None:
        return
    modes = {item.zone_uuid.casefold(): item.mode for item in connections.requirements}
    zones = [item.zone_uuid for item in gaps.requirements] if gaps is not None else []
    if widths is not None:
        zones.extend(item.zone_uuid for item in widths.requirements)
    for zone in zones:
        if modes.get(zone.casefold()) in {"solid", "none"}:
            raise ValueError(f"Zone {zone} thermal geometry conflicts with its pad connection mode")
