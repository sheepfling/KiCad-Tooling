"""Count distinct connected supply contacts against reviewed net scope."""

from collections.abc import Mapping


def qualifying_supply_contacts(
    assignments: Mapping[str, tuple[str, ...]],
    open_numbers: frozenset[str],
    allowed_nets: tuple[str, ...],
) -> tuple[str, ...]:
    """Return interface pin numbers with one eligible native net assignment."""
    return tuple(
        sorted(
            number
            for number, nets in assignments.items()
            if number not in open_numbers
            and len(nets) == 1
            and (not allowed_nets or nets[0] in allowed_nets)
        )
    )


def qualifying_supply_count(
    assignments: Mapping[str, tuple[str, ...]],
    open_numbers: frozenset[str],
    allowed_nets: tuple[str, ...],
    *,
    common_net: bool,
) -> int:
    """Count eligible contacts together or on the largest single native net."""
    contacts = qualifying_supply_contacts(assignments, open_numbers, allowed_nets)
    if not common_net:
        return len(contacts)
    counts: dict[str, int] = {}
    for number in contacts:
        net = assignments[number][0]
        counts[net] = counts.get(net, 0) + 1
    return max(counts.values(), default=0)


def supply_net_minimum_failures(
    assignments: Mapping[str, tuple[str, ...]],
    open_numbers: frozenset[str],
    minimums: Mapping[str, int],
) -> tuple[str, ...]:
    """Describe missing independently reviewed supply contacts per exact net."""
    eligible = qualifying_supply_contacts(assignments, open_numbers, ())
    counts: dict[str, int] = {}
    for number in eligible:
        net = assignments[number][0]
        counts[net] = counts.get(net, 0) + 1
    return tuple(
        f"Supply net {net} has {counts.get(net, 0)} connected contacts; requires {minimum}"
        for net, minimum in sorted(minimums.items())
        if counts.get(net, 0) < minimum
    )


def return_net_minimum_failures(
    assignments: Mapping[str, tuple[str, ...]],
    open_numbers: frozenset[str],
    minimums: Mapping[str, int],
) -> tuple[str, ...]:
    """Describe missing independently reviewed return contacts per exact net."""
    return tuple(
        message.replace("Supply net ", "Return net ", 1)
        for message in supply_net_minimum_failures(assignments, open_numbers, minimums)
    )
