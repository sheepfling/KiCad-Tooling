"""Circular comparison of native PCB placement angles."""


def placement_angle_distance_microdegrees(first: int, second: int) -> int:
    """Return the shortest angular distance on a full turn."""
    difference = abs(first - second) % 360_000_000
    return min(difference, 360_000_000 - difference)
