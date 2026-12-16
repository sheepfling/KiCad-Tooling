"""Exact spacing screen for native return-via centers in a mapped bank."""

from itertools import combinations


def via_center_spacing_satisfied(centers: tuple[tuple[int, int], ...], minimum_um: int) -> bool:
    """Check all distinct physical centers against an inclusive spacing limit."""
    return all(
        (ax - bx) ** 2 + (ay - by) ** 2 >= (minimum_um * 1000) ** 2
        for (ax, ay), (bx, by) in combinations(sorted(set(centers)), 2)
    )
