"""Integer comparisons for authored PCB decoupling placement screens."""


def combined_center_distance_within(first_squared: int, second_squared: int, limit_nm: int) -> bool:
    """Compare the sum of two Euclidean distances to an inclusive limit exactly."""
    remainder = limit_nm**2 - first_squared - second_squared
    return remainder >= 0 and remainder**2 >= 4 * first_squared * second_squared
