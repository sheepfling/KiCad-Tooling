"""Read explicit zone pad connection modes from KiCad board source."""

from .kicad_sexpr import sexpr_atoms, sexpr_field, sexpr_nodes, sexpr_root
from .pcb_zone_pad_connection_models import ZonePadConnectionMode

_MODES: dict[str, ZonePadConnectionMode] = {
    "yes": "solid",
    "no": "none",
    "thru_hole_only": "tht_thermal",
}


def configured_zone_pad_connections(document: str) -> dict[str, ZonePadConnectionMode | None]:
    board = sexpr_root(document, "kicad_pcb")
    result: dict[str, ZonePadConnectionMode | None] = {}
    for zone in sexpr_nodes(document, board, "zone"):
        uuids = sexpr_field(document, zone, "uuid", required=False)
        if not uuids:
            continue
        if len(uuids) != 1 or uuids[0].casefold() in result:
            raise ValueError("Zone UUID must be unique")
        connections = sexpr_nodes(document, zone, "connect_pads")
        if len(connections) > 1:
            raise ValueError("Zone has duplicate pad connection settings")
        mode: ZonePadConnectionMode | None = None
        if connections:
            atoms = sexpr_atoms(document, connections[0])
            if len(atoms) == 1:
                mode = "thermal"
            elif len(atoms) == 2 and atoms[1] in _MODES:
                mode = _MODES[atoms[1]]
            else:
                raise ValueError("Unrecognized zone pad connection mode")
        result[uuids[0].casefold()] = mode
    return result
