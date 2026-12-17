"""Read the canonical copper layer inventory from a saved KiCad board."""

from .kicad_sexpr import sexpr_atoms, sexpr_children, sexpr_nodes, sexpr_root
from .pcb_copper_stack_models import validate_copper_stack


def configured_copper_stack(document: str) -> tuple[str, ...]:
    """Read layer names in saved order, ignoring user-facing aliases and numeric IDs."""
    board = sexpr_root(document, "kicad_pcb")
    nodes = sexpr_nodes(document, board, "layers")
    if len(nodes) != 1:
        raise ValueError("Expected one KiCad layers node")
    layers: list[str] = []
    for node in sexpr_children(document, nodes[0].start + 1, nodes[0].end - 1):
        atoms = sexpr_atoms(document, node)
        if len(atoms) < 3 or not atoms[0].isdigit():
            raise ValueError("Invalid KiCad layer entry")
        if atoms[1].endswith(".Cu"):
            layers.append(atoms[1])
    stack = tuple(layers)
    validate_copper_stack(stack)
    return stack
