"""Read explicit hatch smoothing levels from saved zones."""

from typing import Annotated

from pydantic import Field

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_source import configured_zone_fill_modes

HatchSmoothingLevel = Annotated[int, Field(strict=True, ge=0, le=3)]


def configured_zone_hatch_smoothing_levels(document: str) -> dict[str, int | None]:
    modes = configured_zone_fill_modes(document)
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        fills = sexpr_nodes(document, zone, "fill")
        values = (
            ()
            if not fills
            else sexpr_field(document, fills[0], "hatch_smoothing_level", required=False)
        )
        if len(values) > 1 or (values and values[0] not in {"0", "1", "2", "3"}):
            raise ValueError("Invalid zone hatch smoothing level")
        result[uuids[0].casefold()] = (
            None if modes.get(uuids[0].casefold()) != "hatch" or not values else int(values[0])
        )
    return result
