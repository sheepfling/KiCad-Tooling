"""Read explicitly saved copper clearances from KiCad PCB zones."""

from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers


def configured_zone_clearances(document: str) -> dict[str, int | None]:
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, int | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        if len(uuids) != 1 or uuids[0].casefold() in result:
            raise ValueError("Zone UUID must be unique")
        connections = sexpr_nodes(document, zone, "connect_pads")
        if len(connections) > 1:
            raise ValueError("Zone has duplicate connection settings")
        values = (
            ()
            if not connections
            else sexpr_field(document, connections[0], "clearance", required=False)
        )
        if len(values) > 1:
            raise ValueError("Zone clearance must have one value")
        result[uuids[0].casefold()] = (
            None if not values else distance_nanometers(values[0], "Zone clearance")
        )
    return result
