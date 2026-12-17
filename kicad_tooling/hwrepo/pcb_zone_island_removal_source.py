"""Read saved KiCad zone island removal modes."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_island_removal_models import ZoneIslandRemovalMode

_MODES: dict[str, ZoneIslandRemovalMode] = {"0": "always", "1": "never", "2": "area"}


def configured_zone_island_removals(document: str) -> dict[str, ZoneIslandRemovalMode | None]:
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, ZoneIslandRemovalMode | None] = {}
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
            else sexpr_field(document, fills[0], "island_removal_mode", required=False)
        )
        if len(values) > 1 or (values and values[0] not in _MODES):
            raise ValueError("Zone island removal mode must be explicitly recognized")
        result[uuids[0].casefold()] = None if not values else _MODES[values[0]]
    return result
