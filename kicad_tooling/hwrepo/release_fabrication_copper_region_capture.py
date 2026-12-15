"""Build validated copper regions from one parsed Gerber contour."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .release_fabrication_copper_regions import CopperRegion, Point2, validate_region_contours


def capture_copper_region(
    layer: str,
    layer_index: int,
    net: str,
    coordinates: Sequence[Point2],
    arc_edges: Sequence[tuple[Point2, Point2]],
    boundary_error2: int,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Validate a filled contour and retain its holes and chord uncertainty."""
    vertices, holes = validate_region_contours(
        coordinates,
        path,
        line_number,
        arc_edges=arc_edges,
        boundary_error2=boundary_error2,
    )
    return CopperRegion(layer, layer_index, net, vertices, holes, boundary_error2)


def append_copper_region_contour(
    regions: list[CopperRegion],
    layer: str,
    layer_index: int,
    net: str,
    coordinates: Sequence[Point2],
    arc_edges: Sequence[tuple[Point2, Point2]],
    boundary_error2: int,
    path: Path,
    line_number: int,
) -> None:
    """Validate and append one independently filled Gerber region contour."""
    regions.append(
        capture_copper_region(
            layer,
            layer_index,
            net,
            coordinates,
            arc_edges,
            boundary_error2,
            path,
            line_number,
        )
    )
