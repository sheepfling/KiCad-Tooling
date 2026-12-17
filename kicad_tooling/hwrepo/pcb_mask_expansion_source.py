"""Read signed board-level solder-mask expansion from KiCad source."""

from .kicad_sexpr import SExprSpan, sexpr_atoms, sexpr_leaf_scalar, sexpr_nodes, sexpr_root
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


def mask_expansion_overrides(document: str) -> tuple[tuple[str, int, str], ...]:
    """Resolve explicit pad and footprint margins, preserving zero overrides."""
    def margin(node: SExprSpan) -> int | None:
        value = sexpr_leaf_scalar(document, node, "solder_mask_margin", allow_quoted=False)
        if value is None:
            return None
        negative = value.startswith("-")
        magnitude = distance_nanometers(value[1:] if negative else value, "KiCad mask margin")
        return -magnitude if negative else magnitude

    board = sexpr_root(document, "kicad_pcb")
    observations: list[tuple[str, int, str]] = []
    references: set[str] = set()
    for footprint in sexpr_nodes(document, board, "footprint"):
        footprint_margin = margin(footprint)
        pads = sexpr_nodes(document, footprint, "pad")
        pad_margins = tuple(margin(pad) for pad in pads)
        if footprint_margin is None and all(value is None for value in pad_margins):
            continue
        names = [
            sexpr_atoms(document, prop)[1:3]
            for prop in sexpr_nodes(document, footprint, "property")
        ]
        refs = [atoms[1] for atoms in names if len(atoms) == 2 and atoms[0] == "Reference"]
        if len(refs) != 1 or not refs[0] or refs[0].casefold() in references:
            raise ValueError("Mask overrides require unique explicit footprint references")
        reference = refs[0]
        references.add(reference.casefold())
        numbers: set[str] = set()
        for pad, pad_margin in zip(pads, pad_margins, strict=True):
            atoms = sexpr_atoms(document, pad)
            if len(atoms) < 2 or not atoms[1] or atoms[1] in numbers:
                raise ValueError("Mask overrides require unique numbered pads")
            numbers.add(atoms[1])
            effective = pad_margin if pad_margin is not None else footprint_margin
            if effective is not None:
                observations.append(
                    (
                        f"{reference}.{atoms[1]}",
                        effective,
                        "pad" if pad_margin is not None else "footprint",
                    )
                )
    return tuple(sorted(observations))
