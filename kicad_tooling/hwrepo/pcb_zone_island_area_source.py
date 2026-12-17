"""Read explicitly saved area-based zone island thresholds."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root


def configured_zone_island_areas(document: str) -> dict[str, int | None]:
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
        modes = (
            ()
            if not fills
            else sexpr_field(document, fills[0], "island_removal_mode", required=False)
        )
        areas = (
            () if not fills else sexpr_field(document, fills[0], "island_area_min", required=False)
        )
        area = None
        if modes == ("2",) and len(areas) == 1:
            try:
                value = Decimal(areas[0]) * Decimal(1_000_000_000_000)
            except InvalidOperation as exc:
                raise ValueError("Zone island area must be a finite decimal") from exc
            if not value.is_finite() or value < 0 or value != value.to_integral_value():
                raise ValueError("Zone island area must be nonnegative integer square nanometers")
            area = int(value)
        elif len(modes) > 1 or len(areas) > 1:
            raise ValueError("Zone has duplicate island settings")
        result[uuids[0].casefold()] = area
    return result
