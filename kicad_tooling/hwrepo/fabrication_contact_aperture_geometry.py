"""Geometry shared by source-pad aperture coverage checks."""

from __future__ import annotations

from .fabrication_artwork_models import GerberFeature

_COORDINATE_TOLERANCE_NM = 13


def feature_contains_center(feature: GerberFeature, x_nm: int, y_nm: int) -> bool:
    """Check a centered flash or filled region within Gerber coordinate quantization."""
    if feature.kind == "flash":
        x, y = feature.points[0]
        return (
            abs(round(x * 1_000_000) - x_nm) <= _COORDINATE_TOLERANCE_NM
            and abs(round(y * 1_000_000) - y_nm) <= _COORDINATE_TOLERANCE_NM
        )
    if feature.kind == "region":
        return point_in_region(x_nm, y_nm, feature.points)
    return False


def point_in_region(x_nm: int, y_nm: int, points: tuple[tuple[float, float], ...]) -> bool:
    """Return whether a board-space point lies inside or on a quantized Gerber region."""
    polygon = tuple((round(x * 1_000_000), round(y * 1_000_000)) for x, y in points)
    if len(polygon) < 3:
        return False
    inside = False
    for index, (start_x, start_y) in enumerate(polygon):
        end_x, end_y = polygon[(index + 1) % len(polygon)]
        cross = (x_nm - start_x) * (end_y - start_y) - (y_nm - start_y) * (end_x - start_x)
        if (
            cross == 0
            and min(start_x, end_x) <= x_nm <= max(start_x, end_x)
            and min(start_y, end_y) <= y_nm <= max(start_y, end_y)
        ):
            return True
        delta_y = end_y - start_y
        if delta_y and (start_y > y_nm) != (end_y > y_nm):
            left = (x_nm - start_x) * delta_y
            right = (end_x - start_x) * (y_nm - start_y)
            if (delta_y > 0 and left < right) or (delta_y < 0 and left > right):
                inside = not inside
    return inside
