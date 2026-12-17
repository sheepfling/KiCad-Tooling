"""Read signed KiCad paste ratios and resolve pad/footprint overrides."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import SExprSpan, sexpr_atoms, sexpr_leaf_scalar, sexpr_nodes, sexpr_root


def _ratio(source: str, node: SExprSpan, field: str) -> int | None:
    value = sexpr_leaf_scalar(source, node, field, allow_quoted=False)
    if value is None:
        return None
    try:
        ppm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise ValueError("Paste ratio must be a finite decimal") from exc
    if not ppm.is_finite() or ppm != ppm.to_integral_value():
        raise ValueError("Paste ratio must be finite with integer-ppm precision")
    return int(ppm)


def paste_ratio_settings(source: str) -> tuple[int | None, tuple[tuple[str, int, str], ...]]:
    """Return board ratio and effective explicit overrides, including zero."""
    board = sexpr_root(source, "kicad_pcb")
    setup = sexpr_nodes(source, board, "setup")
    if len(setup) != 1:
        raise ValueError("Expected one setup node in KiCad PCB source")
    board_ratio = _ratio(source, setup[0], "pad_to_paste_clearance_ratio")
    overrides: list[tuple[str, int, str]] = []
    refs: set[str] = set()
    for footprint in sexpr_nodes(source, board, "footprint"):
        local = _ratio(source, footprint, "solder_paste_margin_ratio")
        pads = sexpr_nodes(source, footprint, "pad")
        values = tuple(_ratio(source, pad, "solder_paste_margin_ratio") for pad in pads)
        if local is None and all(value is None for value in values):
            continue
        properties = [
            sexpr_atoms(source, item)[1:3] for item in sexpr_nodes(source, footprint, "property")
        ]
        references = [item[1] for item in properties if len(item) == 2 and item[0] == "Reference"]
        if len(references) != 1 or not references[0] or references[0].casefold() in refs:
            raise ValueError("Paste overrides require unique footprint references")
        ref = references[0]
        refs.add(ref.casefold())
        numbers: set[str] = set()
        for pad, value in zip(pads, values, strict=True):
            atoms = sexpr_atoms(source, pad)
            if len(atoms) < 2 or not atoms[1] or atoms[1] in numbers:
                raise ValueError("Paste overrides require unique numbered pads")
            numbers.add(atoms[1])
            effective = value if value is not None else local
            if effective is not None:
                overrides.append(
                    (f"{ref}.{atoms[1]}", effective, "pad" if value is not None else "footprint")
                )
    return board_ratio, tuple(sorted(overrides))
