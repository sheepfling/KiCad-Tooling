"""Read explicitly saved thermal settings from source-bound PCB zones."""

from typing import Literal

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers
from .pcb_zone_pad_connection_source import configured_zone_pad_connections


def configured_zone_thermal_settings(
    document: str, setting: Literal["thermal_gap", "thermal_bridge_width"]
) -> dict[str, int | None]:
    """Return explicit settings by zone UUID, preserving absent values as unknown."""
    modes = configured_zone_pad_connections(document)
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        if len(uuids) != 1 or uuids[0].casefold() in result:
            raise ValueError("Zone UUID must be unique")
        fills = sexpr_nodes(document, zone, "fill")
        if len(fills) > 1:
            raise ValueError("Zone has duplicate fill settings")
        values = () if not fills else sexpr_field(document, fills[0], setting, required=False)
        if len(values) > 1:
            raise ValueError(f"Zone {setting} must have one value")
        mode = modes.get(uuids[0].casefold())
        value = (
            None
            if not values or mode not in {"thermal", "tht_thermal"}
            else distance_nanometers(values[0], f"Zone {setting}")
        )
        result[uuids[0].casefold()] = value
    return result
