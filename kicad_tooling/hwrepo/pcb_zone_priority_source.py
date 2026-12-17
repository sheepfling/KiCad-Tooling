"""Read saved KiCad zone priorities."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root


def configured_zone_priorities(document: str) -> dict[str, int]:
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        if len(uuids) != 1 or uuids[0].casefold() in result:
            raise ValueError("Zone UUID must be unique")
        values = sexpr_field(document, zone, "priority", required=False)
        if len(values) > 1 or (values and not values[0].isdigit()):
            raise ValueError("Zone priority must be a nonnegative integer")
        result[uuids[0].casefold()] = 0 if not values else int(values[0])
    return result
