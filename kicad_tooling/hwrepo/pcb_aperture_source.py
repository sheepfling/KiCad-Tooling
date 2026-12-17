"""Shared source extraction for KiCad aperture settings and local overrides."""

from collections.abc import Callable

from .kicad_sexpr import SExprSpan, sexpr_atoms, sexpr_leaf_scalar, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers


def signed_aperture_nm(source: str, node: SExprSpan, field: str) -> int | None:
    """Read a signed millimeter field in integer nanometers."""
    value = sexpr_leaf_scalar(source, node, field, allow_quoted=False)
    if value is None:
        return None
    negative = value.startswith("-")
    magnitude = distance_nanometers(value[1:] if negative else value, field)
    return -magnitude if negative else magnitude


def aperture_settings(
    source: str,
    board_field: str,
    local_field: str,
    read_value: Callable[[str, SExprSpan, str], int | None],
) -> tuple[int | None, tuple[tuple[str, int, str], ...]]:
    """Resolve explicit pad values over footprint values, preserving zero."""
    board = sexpr_root(source, "kicad_pcb")
    setup = sexpr_nodes(source, board, "setup")
    if len(setup) != 1:
        raise ValueError("Expected one setup node in KiCad PCB source")
    board_value = read_value(source, setup[0], board_field)
    overrides: list[tuple[str, int, str]] = []
    refs: set[str] = set()
    for footprint in sexpr_nodes(source, board, "footprint"):
        local = read_value(source, footprint, local_field)
        pads = sexpr_nodes(source, footprint, "pad")
        values = tuple(read_value(source, pad, local_field) for pad in pads)
        if local is None and all(value is None for value in values):
            continue
        properties = [
            sexpr_atoms(source, item)[1:3] for item in sexpr_nodes(source, footprint, "property")
        ]
        references = [item[1] for item in properties if len(item) == 2 and item[0] == "Reference"]
        if len(references) != 1 or not references[0] or references[0].casefold() in refs:
            raise ValueError("Aperture overrides require unique footprint references")
        ref = references[0]
        refs.add(ref.casefold())
        numbers: set[str] = set()
        for pad, value in zip(pads, values, strict=True):
            atoms = sexpr_atoms(source, pad)
            if len(atoms) < 2 or not atoms[1] or atoms[1] in numbers:
                raise ValueError("Aperture overrides require unique numbered pads")
            numbers.add(atoms[1])
            effective = value if value is not None else local
            if effective is not None:
                overrides.append(
                    (f"{ref}.{atoms[1]}", effective, "pad" if value is not None else "footprint")
                )
    return board_value, tuple(sorted(overrides))
