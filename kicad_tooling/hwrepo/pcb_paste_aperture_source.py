"""Resolve exact rectangular SMD pad geometry and inherited paste settings."""

from .kicad_sexpr import sexpr_atoms, sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers
from .pcb_paste_margin_source import paste_margin_settings
from .pcb_paste_ratio_source import paste_ratio_settings


def rectangular_paste_source(
    source: str, endpoint: str, expected_footprint: str
) -> tuple[tuple[int, int], int, int]:
    """Read one rectangular SMD pad with an explicit paste layer."""
    board = sexpr_root(source, "kicad_pcb")
    matches: list[tuple[tuple[int, int], str]] = []
    reference, number = endpoint.split(".")
    for footprint in sexpr_nodes(source, board, "footprint"):
        properties = [
            sexpr_atoms(source, node)[1:3] for node in sexpr_nodes(source, footprint, "property")
        ]
        refs = [p[1] for p in properties if len(p) == 2 and p[0] == "Reference"]
        if refs != [reference]:
            continue
        identity = sexpr_atoms(source, footprint)
        if len(identity) < 2 or identity[1] != expected_footprint:
            raise ValueError("Paste aperture footprint identity differs from the requirement")
        for pad in sexpr_nodes(source, footprint, "pad"):
            atoms = sexpr_atoms(source, pad)
            if len(atoms) < 4 or atoms[1] != number:
                continue
            if atoms[2:4] != ("smd", "rect"):
                raise ValueError("Paste aperture requires a rectangular SMD pad")
            layers = sexpr_field(source, pad, "layers")
            if not {"F.Paste", "B.Paste"}.intersection(layers):
                raise ValueError("Paste aperture requires an explicit paste layer")
            size = sexpr_field(source, pad, "size")
            if len(size) != 2:
                raise ValueError("Paste aperture requires two pad dimensions")
            dimensions = tuple(distance_nanometers(v, "Pad size") for v in size)
            matches.append(((dimensions[0], dimensions[1]), number))
    if len(matches) != 1:
        raise ValueError("Paste aperture requires one exact native pad")
    margin, margins = paste_margin_settings(source)
    ratio, ratios = paste_ratio_settings(source)
    local_margin = {key: value for key, value, _ in margins}.get(endpoint, margin or 0)
    local_ratio = {key: value for key, value, _ in ratios}.get(endpoint, ratio or 0)
    return matches[0][0], local_margin, local_ratio
