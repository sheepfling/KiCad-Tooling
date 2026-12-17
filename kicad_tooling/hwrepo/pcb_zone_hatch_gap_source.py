"""Read saved hatch gaps only for zones explicitly using hatch fill."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers
from .pcb_zone_fill_mode_source import configured_zone_fill_modes


def configured_zone_hatch_gaps(document: str) -> dict[str, int | None]:
    modes = configured_zone_fill_modes(document)
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        fills = sexpr_nodes(document, zone, "fill")
        values = () if not fills else sexpr_field(document, fills[0], "hatch_gap", required=False)
        if len(values) > 1:
            raise ValueError("Zone hatch gap must have one value")
        result[uuids[0].casefold()] = (
            None
            if modes.get(uuids[0].casefold()) != "hatch" or not values
            else distance_nanometers(values[0], "Zone hatch gap")
        )
    return result
