"""Integer geometry for the PCB via-under-body review rule."""

from __future__ import annotations


def point_in_ring(x: int, y: int, ring: tuple[tuple[int, int], ...]) -> bool:
    """Return whether an integer point lies inside or on one open polygon ring."""
    inside = False
    for index, (x1, y1) in enumerate(ring):
        x2, y2 = ring[(index + 1) % len(ring)]
        dx, dy = x2 - x1, y2 - y1
        cross = dx * (y - y1) - dy * (x - x1)
        if cross == 0 and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            return True
        if (y1 > y) != (y2 > y) and ((dy > 0 and cross > 0) or (dy < 0 and cross < 0)):
            inside = not inside
    return inside


def circle_intersects_ring(
    x: int,
    y: int,
    radius: int,
    ring: tuple[tuple[int, int], ...],
) -> bool:
    """Return whether an integer circle touches or intersects one polygon ring."""
    if point_in_ring(x, y, ring):
        return True
    radius_squared = radius * radius
    for index, (x1, y1) in enumerate(ring):
        x2, y2 = ring[(index + 1) % len(ring)]
        dx, dy = x2 - x1, y2 - y1
        px, py = x - x1, y - y1
        length_squared = dx * dx + dy * dy
        projection = px * dx + py * dy
        if projection <= 0:
            if px * px + py * py <= radius_squared:
                return True
        elif projection >= length_squared:
            qx, qy = x - x2, y - y2
            if qx * qx + qy * qy <= radius_squared:
                return True
        else:
            cross = dx * py - dy * px
            if cross * cross <= radius_squared * length_squared:
                return True
    return False
