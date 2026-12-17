"""Compare native PCB placement centers in integer nanometers."""


def placement_distance_squared_nm2(first: tuple[int, int], second: tuple[int, int]) -> int:
    """Return the squared distance between two board-frame placement centers."""
    return (first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2
