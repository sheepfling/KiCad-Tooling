"""Shared geometry for rotated oval and capsule Gerber apertures."""

from __future__ import annotations

import math


def oval_centerline_endpoints(
    center: tuple[float, float], length: float, width: float, angle_degrees: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Return end-cap centers for a centered capsule."""
    half_centerline = (length - width) / 2
    angle = math.radians(angle_degrees)
    dx = half_centerline * math.cos(angle)
    dy = half_centerline * math.sin(angle)
    return (center[0] - dx, center[1] - dy), (center[0] + dx, center[1] + dy)


def rotated_oval_bounds(
    center: tuple[float, float], length: float, width: float, angle_degrees: float
) -> tuple[float, float, float, float]:
    """Return exact axis-aligned bounds for the swept circular capsule."""
    half_centerline = (length - width) / 2
    radius = width / 2
    angle = math.radians(angle_degrees)
    half_width = abs(math.cos(angle)) * half_centerline + radius
    half_height = abs(math.sin(angle)) * half_centerline + radius
    return (
        center[0] - half_width,
        center[1] - half_height,
        center[0] + half_width,
        center[1] + half_height,
    )
