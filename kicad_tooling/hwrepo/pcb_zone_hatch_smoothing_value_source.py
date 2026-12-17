"""Read explicit hatch smoothing values in parts per million."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_source import configured_zone_fill_modes


def configured_zone_hatch_smoothing_values(document: str) -> dict[str, int | None]:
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
            else sexpr_field(document, fills[0], "hatch_smoothing_value", required=False)
        )
        if len(values) > 1:
            raise ValueError("Zone hatch smoothing value must be unique")
        value = None
        if modes.get(uuids[0].casefold()) == "hatch" and values:
            try:
                scaled = Decimal(values[0]) * 1_000_000
            except InvalidOperation as exc:
                raise ValueError("Invalid hatch smoothing value") from exc
            if (
                not scaled.is_finite()
                or not 0 <= scaled <= 1_000_000
                or scaled != scaled.to_integral_value()
            ):
                raise ValueError(
                    "Hatch smoothing value must be between zero and one at ppm precision"
                )
            value = int(scaled)
        result[uuids[0].casefold()] = value
    return result
