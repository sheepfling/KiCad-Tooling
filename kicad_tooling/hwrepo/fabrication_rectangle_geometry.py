"""Geometry shared by rotated rectangular Gerber aperture consumers."""

from __future__ import annotations

import math


def rotated_rectangle_vertices(
    center: tuple[float, float], width: float, height: float, angle_degrees: float
) -> tuple[tuple[float, float], ...]:
    """Return four counterclockwise world-space corners for a rotated rectangle."""
    half_width, half_height = width / 2, height / 2
    angle = math.radians(angle_degrees)
    cosine, sine = math.cos(angle), math.sin(angle)
    return tuple(
        (
            center[0] + x * cosine - y * sine,
            center[1] + x * sine + y * cosine,
        )
        for x, y in (
            (-half_width, -half_height),
            (half_width, -half_height),
            (half_width, half_height),
            (-half_width, half_height),
        )
    )


def rotated_rectangle_bounds(
    center: tuple[float, float], width: float, height: float, angle_degrees: float
) -> tuple[float, float, float, float]:
    """Return exact axis-aligned bounds for a rotated rectangle."""
    vertices = rotated_rectangle_vertices(center, width, height, angle_degrees)
    xs, ys = zip(*vertices, strict=True)
    return min(xs), min(ys), max(xs), max(ys)
