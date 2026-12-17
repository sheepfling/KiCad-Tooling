"""Read explicit hatch border algorithms from saved zones."""

from typing import Literal, cast

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_source import configured_zone_fill_modes

HatchBorderAlgorithm = Literal["min_thickness", "hatch_thickness"]


def configured_zone_hatch_borders(document: str) -> dict[str, HatchBorderAlgorithm | None]:
    modes = configured_zone_fill_modes(document)
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, HatchBorderAlgorithm | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        fills = sexpr_nodes(document, zone, "fill")
        values = (
            ()
            if not fills
            else sexpr_field(document, fills[0], "hatch_border_algorithm", required=False)
        )
        if len(values) > 1 or (values and values[0] not in {"min_thickness", "hatch_thickness"}):
            raise ValueError("Invalid zone hatch border algorithm")
        result[uuids[0].casefold()] = (
            None
            if modes.get(uuids[0].casefold()) != "hatch" or not values
            else cast(HatchBorderAlgorithm, values[0])
        )
    return result
