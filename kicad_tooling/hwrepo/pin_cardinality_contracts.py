"""Check assigned-net diversity against guaranteed relationship closure."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_cardinality_contracts(
    rules: tuple["PinRelationshipRule", ...],
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
    allowed: Mapping[tuple[str, str], set[str]],
    excluded: Mapping[tuple[str, str], set[str]],
) -> None:
    """Reject bounds contradicted by common roots or explicit separation."""
    for rule in rules:
        if rule.minimum_distinct_nets is None and rule.maximum_distinct_nets is None:
            continue
        group = {roots.get(("pin", pin.casefold()), ("pin", pin.casefold())) for pin in rule.pins}
        if rule.minimum_distinct_nets is not None and len(group) < rule.minimum_distinct_nets:
            raise ValueError(
                f"Distinct net minimum for {rule.id!r} conflicts with common-net rules"
            )
        choices = [
            set(named[root])
            if named.get(root)
            else allowed[root] - excluded.get(root, set())
            if root in allowed
            else None
            for root in group
        ]
        if (
            rule.minimum_distinct_nets is not None
            and maximum_distinct_net_count(choices) < rule.minimum_distinct_nets
        ):
            raise ValueError(f"Distinct net minimum for {rule.id!r} conflicts with allowed nets")
        lower = minimum_guaranteed_distinct_nets(choices)
        if rule.maximum_distinct_nets == 1:
            finite = [choice for choice in choices if choice is not None]
            if finite and not finite[0].intersection(*finite[1:]):
                lower = max(lower, 2)
        for separate in rules:
            if separate.topology != "separate_nets":
                continue
            separate_roots = {
                roots.get(("pin", pin.casefold()), ("pin", pin.casefold())) for pin in separate.pins
            }
            lower = max(lower, len(group & separate_roots))
        if rule.maximum_distinct_nets is not None and lower > rule.maximum_distinct_nets:
            raise ValueError(f"Distinct net maximum for {rule.id!r} conflicts with net constraints")


def minimum_guaranteed_distinct_nets(choices: list[set[str] | None]) -> int:
    """Return a safe lower bound from mutually disjoint allowed domains.

    Unrestricted roots can share any selected net. The greedy selection is
    conservative when domains overlap and never rejects a feasible contract.
    """
    finite = sorted(
        (choice for choice in choices if choice),
        key=lambda choice: (len(choice), sorted(choice)),
    )
    used: set[str] = set()
    count = 0
    for choice in finite:
        if used.isdisjoint(choice):
            used.update(choice)
            count += 1
    return max(int(bool(choices)), count)


def maximum_distinct_net_count(choices: list[set[str] | None]) -> int:
    """Count assignable distinct nets using maximum bipartite matching.

    Each unrestricted root can use a fresh net.
    """
    finite = [choice for choice in choices if choice is not None]
    owners: dict[str, int] = {}

    def assign(index: int, visited: set[str]) -> bool:
        for net in sorted(finite[index] - visited):
            visited.add(net)
            owner = owners.get(net)
            if owner is None or assign(owner, visited):
                owners[net] = index
                return True
        return False

    return len(choices) - len(finite) + sum(assign(i, set()) for i in range(len(finite)))
