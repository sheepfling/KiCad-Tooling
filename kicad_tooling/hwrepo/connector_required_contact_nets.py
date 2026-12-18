"""Compare reviewed contact pin nets with retained interface assignments."""

from collections.abc import Mapping


def required_contact_net_mismatches(
    required: Mapping[str, str],
    pin_map: Mapping[str, str],
    observed: Mapping[str, tuple[str, ...]],
    intentionally_open: frozenset[str],
) -> tuple[str, ...]:
    """Render exact mismatches in stable interface-pin order."""
    return tuple(
        f"{pin_map[number]} (interface {number}) is on "
        f"{', '.join(observed[number]) or 'unconnected'}; expected {net}"
        for number, net in sorted(required.items())
        if number in pin_map
        and number in observed
        and (number in intentionally_open or observed[number] != (net,))
    )
