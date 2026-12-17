"""Spatial grouping of distinct thermal-via centers."""

from __future__ import annotations


def thermal_via_group_sizes(
    points: tuple[tuple[int, int], ...], maximum_link_um: int
) -> tuple[int, ...]:
    """Return descending component sizes under an inclusive center-distance link."""
    remaining = set(points)
    maximum_squared = (maximum_link_um * 1000) ** 2
    sizes: list[int] = []
    while remaining:
        pending = [remaining.pop()]
        size = 0
        while pending:
            x, y = pending.pop()
            size += 1
            neighbors = {
                (a, b) for a, b in remaining if (a - x) ** 2 + (b - y) ** 2 <= maximum_squared
            }
            remaining.difference_update(neighbors)
            pending.extend(neighbors)
        sizes.append(size)
    return tuple(sorted(sizes, reverse=True))
