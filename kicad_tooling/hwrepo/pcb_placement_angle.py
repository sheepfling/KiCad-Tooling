"""Circular comparison of native PCB placement angles."""


def placement_angle_distance_microdegrees(first: int, second: int) -> int:
    """Return the shortest angular distance on a full turn."""
    difference = abs(first - second) % 360_000_000
    return min(difference, 360_000_000 - difference)


def placement_angle_ranges_overlap(ranges: tuple[tuple[int, int], ...]) -> bool:
    """Check whether all inclusive circular angle ranges share a microdegree."""
    turn = 360_000_000
    possible = [(0, turn - 1)]
    for center, tolerance in ranges:
        if tolerance >= turn // 2:
            continue
        start = (center - tolerance) % turn
        end = (center + tolerance) % turn
        allowed = [(start, end)] if start <= end else [(0, end), (start, turn - 1)]
        possible = [
            (max(a, c), min(b, d))
            for a, b in possible
            for c, d in allowed
            if max(a, c) <= min(b, d)
        ]
        if not possible:
            return False
    return True
