"""Read signed board-level solder-mask expansion from KiCad source."""

from .kicad_sexpr import sexpr_leaf_scalar, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers


def configured_mask_expansion_nm(document: str) -> int | None:
    """Read the saved pad-to-mask clearance, including negative expansion."""
    board = sexpr_root(document, "kicad_pcb")
    setup = sexpr_nodes(document, board, "setup")
    if len(setup) != 1:
        raise ValueError("Expected one setup node in KiCad PCB source")
    value = sexpr_leaf_scalar(document, setup[0], "pad_to_mask_clearance", allow_quoted=False)
    if value is None:
        return None
    negative = value.startswith("-")
    magnitude = distance_nanometers(value[1:] if negative else value, "KiCad mask expansion")
    return -magnitude if negative else magnitude
