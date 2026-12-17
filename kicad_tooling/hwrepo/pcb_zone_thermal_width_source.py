"""Read explicitly saved zone thermal bridge widths from KiCad board source."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers


def configured_zone_thermal_widths(document: str) -> dict[str, int | None]:
    """Return widths keyed by zone UUID, retaining absent settings as unknown."""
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
        values = (
            ()
            if not fills
            else sexpr_field(document, fills[0], "thermal_bridge_width", required=False)
        )
        if len(values) > 1:
            raise ValueError("Zone thermal bridge width must have one value")
        width = None if not values else distance_nanometers(values[0], "Zone thermal bridge width")
        result[uuids[0].casefold()] = width
    return result
