"""Read saved zone thermal gaps."""

from .pcb_zone_thermal_source import configured_zone_thermal_settings


def configured_zone_thermal_gaps(document: str) -> dict[str, int | None]:
    return configured_zone_thermal_settings(document, "thermal_gap")
