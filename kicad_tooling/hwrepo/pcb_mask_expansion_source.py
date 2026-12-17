"""Read signed KiCad solder-mask expansion settings."""

from .kicad_sexpr import sexpr_nodes, sexpr_root
from .pcb_aperture_source import aperture_settings, signed_aperture_nm


def configured_mask_expansion_nm(source: str) -> int | None:
    """Return the explicit board expansion, if saved."""
    board = sexpr_root(source, "kicad_pcb")
    setup = sexpr_nodes(source, board, "setup")
    if len(setup) != 1:
        raise ValueError("Expected one setup node in KiCad PCB source")
    return signed_aperture_nm(source, setup[0], "pad_to_mask_clearance")


def mask_expansion_overrides(source: str) -> tuple[tuple[str, int, str], ...]:
    """Return effective explicit pad and footprint expansion overrides."""
    _, overrides = aperture_settings(
        source, "pad_to_mask_clearance", "solder_mask_margin", signed_aperture_nm
    )
    return overrides
