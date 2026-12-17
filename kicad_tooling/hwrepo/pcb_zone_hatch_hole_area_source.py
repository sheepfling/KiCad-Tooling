"""Read explicit hatch hole areas in integer square nanometers."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_source import configured_zone_fill_modes


def configured_zone_hatch_hole_areas(document: str) -> dict[str, int | None]:
    modes = configured_zone_fill_modes(document)
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        fills = sexpr_nodes(document, zone, "fill")
        areas = (
            ()
            if not fills
            else sexpr_field(document, fills[0], "hatch_min_hole_area", required=False)
        )
        if len(areas) > 1:
            raise ValueError("Zone hatch hole area must have one value")
        area = None
        if modes.get(uuids[0].casefold()) == "hatch" and areas:
            try:
                value = Decimal(areas[0]) * 1_000_000_000_000
            except InvalidOperation as exc:
                raise ValueError("Invalid zone hatch hole area") from exc
            if not value.is_finite() or value < 0 or value != value.to_integral_value():
                raise ValueError(
                    "Zone hatch hole area must be nonnegative integer square nanometers"
                )
            area = int(value)
        result[uuids[0].casefold()] = area
    return result
