"""Read native polygon and hatch zone fill modes."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_models import ZoneFillMode


def configured_zone_fill_modes(document: str) -> dict[str, ZoneFillMode | None]:
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, ZoneFillMode | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        if len(uuids) != 1 or uuids[0].casefold() in result:
            raise ValueError("Zone UUID must be unique")
        fills = sexpr_nodes(document, zone, "fill")
        if len(fills) > 1:
            raise ValueError("Zone has duplicate fill settings")
        modes = () if not fills else sexpr_field(document, fills[0], "mode", required=False)
        if not fills:
            mode = None
        elif not modes:
            mode = "polygons"
        elif modes == ("hatch",):
            mode = "hatch"
        else:
            raise ValueError("Unrecognized zone fill mode")
        result[uuids[0].casefold()] = mode
    return result
