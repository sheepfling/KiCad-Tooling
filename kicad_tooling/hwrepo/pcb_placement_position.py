"""Compare native PCB placement centers in integer nanometers."""


def placement_distance_squared_nm2(first: tuple[int, int], second: tuple[int, int]) -> int:
    """Return the squared distance between two board-frame placement centers."""
    return (first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2


def _radical_leq(integer: int, coefficient: int, radicand: int) -> bool:
    """Compare integer + coefficient * sqrt(radicand) with zero exactly."""
    if coefficient == 0 or radicand == 0:
        return integer <= 0
    if coefficient > 0:
        return integer <= 0 and coefficient**2 * radicand <= integer**2
    return integer <= 0 or integer**2 <= coefficient**2 * radicand


def placement_position_ranges_overlap(ranges: tuple[tuple[tuple[int, int], int], ...]) -> bool:
    """Check continuous intersection of inclusive board-frame distance disks.

    Radii are in nanometers. A nonempty intersection need not contain an integer
    nanometer grid point.
    """
    if not ranges:
        return True
    for (x, y), _ in ranges:
        if all((x - cx) ** 2 + (y - cy) ** 2 <= radius**2 for (cx, cy), radius in ranges):
            return True
    for index, ((x, y), first_radius) in enumerate(ranges):
        for (other_x, other_y), second_radius in ranges[index + 1 :]:
            dx, dy = other_x - x, other_y - y
            distance_squared = dx * dx + dy * dy
            if not distance_squared:
                continue
            a = first_radius**2 - second_radius**2 + distance_squared
            h = 4 * distance_squared * first_radius**2 - a * a
            if h < 0:
                continue
            denominator = 2 * distance_squared
            for sign in (-1, 1):
                inside = True
                for (cx, cy), radius in ranges:
                    ux = denominator * (x - cx) + a * dx
                    uy = denominator * (y - cy) + a * dy
                    integer = ux * ux + uy * uy + h * distance_squared - radius**2 * denominator**2
                    coefficient = sign * 2 * (-ux * dy + uy * dx)
                    if not _radical_leq(integer, coefficient, h):
                        inside = False
                        break
                if inside:
                    return True
    return False
