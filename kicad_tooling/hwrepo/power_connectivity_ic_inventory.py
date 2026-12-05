"""Native pin inventories shared by IC power-connectivity coverage checks."""

from __future__ import annotations

from dataclasses import dataclass

from .component_references import is_integrated_circuit_reference
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class IntegratedCircuitPinInventory:
    """One fitted U/IC and its native pin types with inventory diagnostics."""

    reference: str
    pin_numbers: tuple[str, ...]
    typed_pins: tuple[tuple[str, str], ...]
    issues: tuple[str, ...]


def fitted_integrated_circuit_pin_inventories(
    observed: NetlistContract,
) -> tuple[IntegratedCircuitPinInventory, ...]:
    """Return exact fitted U/IC pin inventories and incomplete-evidence issues."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    typed_by_reference: dict[str, list[tuple[str, str]]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        if "." not in pin:
            continue
        reference = pin.rsplit(".", maxsplit=1)[0]
        typed_by_reference.setdefault(reference.casefold(), []).append(
            (pin, electrical_type.casefold())
        )

    results: list[IntegratedCircuitPinInventory] = []
    references = sorted(
        (
            reference
            for reference in observed.components
            if is_integrated_circuit_reference(reference) and reference.casefold() not in dnp
        ),
        key=lambda item: (item.casefold(), item),
    )
    for reference in references:
        key = reference.casefold()
        numbers = inventories.get(key, ())
        typed_pins = tuple(
            sorted(typed_by_reference.get(key, ()), key=lambda item: (item[0].casefold(), item[0]))
        )
        typed_pin_keys = {pin.casefold() for pin, _electrical_type in typed_pins}
        issues: list[str] = []
        if not numbers:
            issues.append(f"{reference} has no complete native pin-number inventory")
        inventory_numbers = {number.casefold() for number in numbers}
        outside_inventory = sorted(
            (
                pin
                for pin, _electrical_type in typed_pins
                if pin.rsplit(".", maxsplit=1)[1].casefold() not in inventory_numbers
            ),
            key=lambda item: (item.casefold(), item),
        )
        if outside_inventory:
            issues.append(f"{reference} has typed pins outside its inventory: {outside_inventory}")
        missing_types = sorted(
            (
                f"{reference}.{number}"
                for number in numbers
                if f"{reference}.{number}".casefold() not in typed_pin_keys
            ),
            key=lambda item: (item.casefold(), item),
        )
        if missing_types:
            issues.append(f"{reference} has pins without native electrical types: {missing_types}")
        results.append(
            IntegratedCircuitPinInventory(
                reference=reference,
                pin_numbers=numbers,
                typed_pins=typed_pins,
                issues=tuple(issues),
            )
        )
    return tuple(results)
