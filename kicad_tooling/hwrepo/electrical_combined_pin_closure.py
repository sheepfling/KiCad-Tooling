"""Reconcile mandatory exact assignments through authored pin relationships."""

from collections.abc import Mapping

from .electrical_power_assignment_inventory import OptionalSourceGroupNetAssignment
from .pin_connectivity_models import PinConnectivityAnalysis, PinRelationshipRule
from .pin_relationship_closure import validate_pin_relationship_closure


def validate_combined_pin_closure(
    relationships: PinConnectivityAnalysis | None,
    sources: tuple[Mapping[str, str], ...],
    optional_groups: tuple[OptionalSourceGroupNetAssignment, ...] = (),
    extra_rules: tuple[PinRelationshipRule, ...] = (),
    alternative_rules: tuple[tuple[PinRelationshipRule, ...], ...] = (),
) -> None:
    """Check all mandatory assignments together, preserving exact net names."""
    combined: dict[str, str] = {}
    for source in sources:
        for pin, net in source.items():
            key = pin.casefold()
            if key in combined and combined[key] != net:
                raise ValueError(f"Combined pin assignments conflict for {pin!r}")
            combined[key] = net
    rules = (() if relationships is None else relationships.rules) + extra_rules
    validate_pin_relationship_closure(rules, combined)

    def compatible_groups(
        index: int, current: dict[str, str], selected: tuple[PinRelationshipRule, ...]
    ) -> bool:
        if index == len(optional_groups):
            return True
        alternative = optional_groups[index]
        for endpoint in alternative.group.endpoints:
            if any(
                current.get(pin.casefold(), alternative.net) != alternative.net
                for pin in endpoint.pins
            ):
                continue
            trial = dict(current)
            trial.update((pin.casefold(), alternative.net) for pin in endpoint.pins)
            try:
                validate_pin_relationship_closure(rules + selected, trial)
            except ValueError:
                continue
            if compatible_groups(index + 1, trial, selected):
                return True
        return False

    def compatible_rules(index: int, selected: tuple[PinRelationshipRule, ...]) -> bool:
        if index == len(alternative_rules):
            return compatible_groups(0, combined, selected)
        for rule in alternative_rules[index]:
            try:
                validate_pin_relationship_closure(rules + selected + (rule,), combined)
            except ValueError:
                continue
            if compatible_rules(index + 1, selected + (rule,)):
                return True
        return False

    if not compatible_rules(0, ()):
        if alternative_rules:
            raise ValueError("Named power peer alternatives have no compatible net combination")
        groups = ", ".join(item.group.id for item in optional_groups)
        raise ValueError(f"Power source groups {groups!r} have no compatible endpoint combination")
