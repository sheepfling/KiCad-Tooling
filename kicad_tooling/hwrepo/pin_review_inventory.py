"""Check complete authored pin review coverage against native symbol inventories."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_references

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_reviewed_pin_inventories(
    inventories: Mapping[str, tuple[str, ...]], rules: tuple["PinRelationshipRule", ...]
) -> None:
    """Require unique pin numbers and an authored rule for every listed pin."""
    if len({ref.casefold() for ref in inventories}) != len(inventories):
        raise ValueError("Reviewed inventory component references must be unique")
    reviewed = {
        pin.casefold()
        for rule in rules
        for pin in (*rule.pins, *rule.required_peer_pins, *rule.exact_net_members)
    }
    for ref, numbers in inventories.items():
        if (
            not numbers
            or any("." in n for n in numbers)
            or len({n.casefold() for n in numbers}) != len(numbers)
        ):
            raise ValueError(f"Reviewed inventory {ref!r} requires unique exact pin numbers")
        missing = sorted(
            f"{ref}.{number}" for number in numbers if f"{ref}.{number}".casefold() not in reviewed
        )
        if missing:
            raise ValueError(
                f"Reviewed inventory {ref!r} has pins without relationship rules {missing}"
            )
        declared = {f"{ref}.{number}".casefold() for number in numbers}
        outside = sorted(
            {
                pin
                for rule in rules
                for pin in (
                    *rule.pins,
                    *rule.required_peer_pins,
                    *rule.allowed_peer_pins,
                    *rule.forbidden_peer_pins,
                    *rule.peer_pins,
                    *rule.exact_net_members,
                )
                if pin.rpartition(".")[0].casefold() == ref.casefold()
                and pin.casefold() not in declared
            }
        )
        if outside:
            raise ValueError(f"Reviewed inventory {ref!r} excludes referenced pins {outside}")


def reviewed_pin_inventory_checks(
    inventories: Mapping[str, tuple[str, ...]], observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare complete native pin inventories to the explicitly reviewed set."""
    native = casefolded_unique_index(observed.component_pin_numbers)
    incomplete = {
        ref.casefold() for ref in incomplete_symbol_references(observed, tuple(inventories))
    }
    checks: list[ElectricalCheck] = []
    for ref, numbers in sorted(inventories.items()):
        actual = native.get(ref.casefold())
        valid = (
            ref.casefold() not in incomplete
            and actual is not None
            and len({n.casefold() for n in actual}) == len(actual)
            and {n.casefold() for n in actual} == {n.casefold() for n in numbers}
        )
        checks.append(
            ElectricalCheck(
                id=f"pin-connectivity/inventory/{ref}",
                status="PASS" if valid else "FAIL",
                detail=f"Reviewed pins {sorted(numbers)} for {ref}; native inventory {actual!r}.",
            )
        )
    return tuple(checks)
