"""Integer comparisons for authored PCB decoupling placement screens."""


def combined_center_distance_within(first_squared: int, second_squared: int, limit_nm: int) -> bool:
    """Compare the sum of two Euclidean distances to an inclusive limit exactly."""
    remainder = limit_nm**2 - first_squared - second_squared
    return remainder >= 0 and remainder**2 >= 4 * first_squared * second_squared


def placement_limits_satisfied(
    *,
    supply_squared: int | None,
    return_squared: int | None,
    via_squared: int | None,
    nearby_via_count: int,
    max_supply_um: int | None,
    max_return_um: int | None,
    max_via_um: int | None,
    max_combined_um: int | None,
    min_vias: int | None,
) -> bool:
    """Compare all configured limits against the same candidate's measurements."""
    for squared, maximum in (
        (supply_squared, max_supply_um),
        (return_squared, max_return_um),
        (via_squared, max_via_um),
    ):
        if maximum is not None and (squared is None or squared > (maximum * 1000) ** 2):
            return False
    if min_vias is not None and nearby_via_count < min_vias:
        return False
    return max_combined_um is None or (
        supply_squared is not None
        and return_squared is not None
        and combined_center_distance_within(supply_squared, return_squared, max_combined_um * 1000)
    )
