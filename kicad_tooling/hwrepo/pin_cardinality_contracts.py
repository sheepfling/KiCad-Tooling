"""Check assigned-net diversity against guaranteed relationship closure."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_cardinality_contracts(
    rules: tuple["PinRelationshipRule", ...],
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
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
        lower = max(1, len({name for root in group for name in named.get(root, ())}))
        for separate in rules:
            if separate.topology != "separate_nets":
                continue
            separate_roots = {
                roots.get(("pin", pin.casefold()), ("pin", pin.casefold())) for pin in separate.pins
            }
            lower = max(lower, len(group & separate_roots))
        if rule.maximum_distinct_nets is not None and lower > rule.maximum_distinct_nets:
            raise ValueError(f"Distinct net maximum for {rule.id!r} conflicts with separate nets")
