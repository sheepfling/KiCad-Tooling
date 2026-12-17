"""Read explicit hatch angles for zones using hatch fill."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_fill_mode_source import configured_zone_fill_modes

FULL_TURN_UDEG = 360_000_000


def hatch_angle_microdegrees(value: str) -> int:
    """Read a signed angle at microdegree precision and normalize full turns."""
    try:
        angle = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise ValueError("Invalid hatch orientation") from exc
    if not angle.is_finite() or angle != angle.to_integral_value():
        raise ValueError("Hatch orientation must be finite with microdegree precision")
    return int(angle) % FULL_TURN_UDEG


def configured_zone_hatch_orientations(document: str) -> dict[str, int | None]:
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
            else sexpr_field(document, fills[0], "hatch_orientation", required=False)
        )
        if len(values) > 1:
            raise ValueError("Zone hatch orientation must have one value")
        result[uuids[0].casefold()] = (
            None
            if modes.get(uuids[0].casefold()) != "hatch" or not values
            else hatch_angle_microdegrees(values[0])
        )
    return result
