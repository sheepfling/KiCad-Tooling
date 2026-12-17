"""Integer geometry for the spread of counted thermal-via centers."""

from __future__ import annotations


def _turn(a: tuple[int, int], b: tuple[int, int], c: tuple[int, int]) -> int:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def via_center_hull_area_twice_nm2(points: tuple[tuple[int, int], ...]) -> int:
    """Return twice the convex hull area of distinct centers in square nanometers."""
    ordered = sorted(set(points))
    if len(ordered) < 3:
        return 0

    def half_hull(sequence: list[tuple[int, int]]) -> list[tuple[int, int]]:
        hull: list[tuple[int, int]] = []
        for point in sequence:
            while len(hull) >= 2 and _turn(hull[-2], hull[-1], point) <= 0:
                hull.pop()
            hull.append(point)
        return hull

    hull = half_hull(ordered)[:-1] + half_hull(ordered[::-1])[:-1]
    return abs(
        sum(
            x * hull[(index + 1) % len(hull)][1] - y * hull[(index + 1) % len(hull)][0]
            for index, (x, y) in enumerate(hull)
        )
    )


def via_center_centroid_offset_squared(
    points: tuple[tuple[int, int], ...],
    pad_center: tuple[int, int],
) -> tuple[int, int] | None:
    """Return squared offset as an exact numerator and denominator, or no centers."""
    centers = set(points)
    count = len(centers)
    if not count:
        return None
    dx = sum(x - pad_center[0] for x, _ in centers)
    dy = sum(y - pad_center[1] for _, y in centers)
    return dx * dx + dy * dy, count * count


def occupied_via_quadrants(
    points: tuple[tuple[int, int], ...], center: tuple[int, int]
) -> tuple[str, ...]:
    """Return occupied board-axis quadrants, excluding points on either axis."""
    return tuple(
        sorted(
            {
                ("+" if x > center[0] else "-") + ("+" if y > center[1] else "-")
                for x, y in points
                if x != center[0] and y != center[1]
            }
        )
    )


def nearest_via_center_distance_squared(
    points: tuple[tuple[int, int], ...], center: tuple[int, int]
) -> int | None:
    """Return the exact squared distance to the nearest counted center."""
    return min(((x - center[0]) ** 2 + (y - center[1]) ** 2 for x, y in points), default=None)


def via_centers_within_radius(
    points: tuple[tuple[int, int], ...], center: tuple[int, int], radius_um: int
) -> tuple[tuple[int, int], ...]:
    """Return distinct centers within an inclusive pad-centered radius."""
    return tuple(
        sorted(
            {
                (x, y)
                for x, y in points
                if (x - center[0]) ** 2 + (y - center[1]) ** 2 <= (radius_um * 1000) ** 2
            }
        )
    )
