"""Bound curved Gerber-region contour expansion."""

from __future__ import annotations

import re
from collections.abc import MutableSequence
from itertools import pairwise
from pathlib import Path
from typing import cast

from .release_fabrication_copper_arcs import GerberArc, arc_polyline
from .release_fabrication_copper_regions import MAX_REGION_VERTICES, GerberInputError, Point2


def append_region_arc(
    vertices: MutableSequence[Point2],
    start2: Point2,
    match: re.Match[str],
    *,
    clockwise: bool,
    path: Path,
    line: int,
    arc_edges: MutableSequence[tuple[Point2, Point2]] | None = None,
) -> tuple[Point2, int]:
    """Append one matched chord-bounded arc and return its endpoint and error bound."""
    end2 = (int(_match_group(match, "x")) * 2, int(_match_group(match, "y")) * 2)
    arc = GerberArc(
        (
            start2[0] + int(_match_group(match, "i")) * 2,
            start2[1] + int(_match_group(match, "j")) * 2,
        ),
        clockwise=clockwise,
    )
    approximation = arc_polyline(start2, end2, arc)
    added_points = approximation.points2[1:]
    if len(vertices) + len(added_points) > MAX_REGION_VERTICES + 1:
        raise GerberInputError(f"{path.name}:{line} region exceeds {MAX_REGION_VERTICES} vertices")
    if arc_edges is not None:
        arc_points = (start2, *added_points)
        arc_edges.extend(pairwise(arc_points))
    vertices.extend(added_points)
    return end2, approximation.error2


def _match_group(match: re.Match[str], group: str) -> str:
    return cast(str, match.group(group))
