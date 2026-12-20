"""Exact native pin-number evidence with case-insensitive component references."""

from collections import Counter, defaultdict
from collections.abc import Mapping

from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract


def exact_pin_metadata(mapping: Mapping[str, str], pin: str) -> str | None:
    """Look up one native pin's metadata without folding its number."""
    if not is_native_pin_reference(pin):
        return None
    key = native_pin_key(pin)
    matches = [
        value
        for candidate, value in mapping.items()
        if is_native_pin_reference(candidate) and native_pin_key(candidate) == key
    ]
    return matches[0] if len(matches) == 1 else None


def exact_pin_assignments(observed: NetlistContract) -> dict[tuple[str, str], str]:
    """Return uniquely inventoried, connected native pins and their exact nets."""
    components = Counter(reference.casefold() for reference in observed.components)
    inventory_records: dict[str, list[tuple[str, ...]]] = defaultdict(list)
    for reference, numbers in observed.component_pin_numbers.items():
        inventory_records[reference.casefold()].append(numbers)
    inventories = {
        reference: set(records[0])
        for reference, records in inventory_records.items()
        if components[reference] == 1
        and len(records) == 1
        and len(set(records[0])) == len(records[0])
    }
    unusable = {
        native_pin_key(pin)
        for pins in observed.unconnected_nets.values()
        for pin in pins
        if is_native_pin_reference(pin)
    }
    types: dict[tuple[str, str], list[str]] = defaultdict(list)
    spellings: dict[tuple[str, str], set[str]] = defaultdict(set)
    for pin in observed.pin_functions:
        if is_native_pin_reference(pin):
            spellings[native_pin_key(pin)].add(pin)
    for pin, kind in observed.pin_electrical_types.items():
        if is_native_pin_reference(pin):
            types[native_pin_key(pin)].append(kind)
            spellings[native_pin_key(pin)].add(pin)
    unusable.update(
        key
        for key, kinds in types.items()
        if len(kinds) != 1 or kinds[0].casefold() == "no_connect"
    )
    assignments: dict[tuple[str, str], list[str]] = defaultdict(list)
    inconsistent: set[str] = set()
    for net, pins in observed.nets.items():
        for pin in pins:
            if not is_native_pin_reference(pin):
                reference, separator, _ = pin.rpartition(".")
                if separator and reference.casefold() in inventories:
                    inconsistent.add(reference.casefold())
                continue
            key = native_pin_key(pin)
            spellings[key].add(pin)
            reference, number = key
            if reference in inventories and number not in inventories[reference]:
                inconsistent.add(reference)
            assignments[key].append(net)
    return {
        key: nets[0]
        for key, nets in assignments.items()
        if key not in unusable
        and key[0] not in inconsistent
        and key[1] in inventories.get(key[0], ())
        and len(nets) == 1
        and len(spellings[key]) == 1
    }


def native_pin_assignment_issue(observed: NetlistContract, pin: str) -> str | None:
    """Explain unusable evidence for an exact pin without folding its number."""
    if not is_native_pin_reference(pin):
        return "has an invalid native pin reference"
    key = native_pin_key(pin)
    spellings: set[str] = set()
    assignments: list[str] = []
    kinds: list[str] = []
    for candidate in observed.pin_functions:
        if is_native_pin_reference(candidate) and native_pin_key(candidate) == key:
            spellings.add(candidate)
    for candidate, kind in observed.pin_electrical_types.items():
        if is_native_pin_reference(candidate) and native_pin_key(candidate) == key:
            spellings.add(candidate)
            kinds.append(kind)
    for net, pins in observed.nets.items():
        for candidate in pins:
            if is_native_pin_reference(candidate) and native_pin_key(candidate) == key:
                spellings.add(candidate)
                assignments.append(net)
    for pins in observed.unconnected_nets.values():
        for candidate in pins:
            if is_native_pin_reference(candidate) and native_pin_key(candidate) == key:
                spellings.add(candidate)
                if len(spellings) > 1:
                    return "has conflicting pin spellings"
                return "is explicitly unconnected in native evidence"
    if len(spellings) > 1:
        return "has conflicting pin spellings"
    if len(assignments) > 1:
        return "has repeated net assignments"
    if any(kind.casefold() == "no_connect" for kind in kinds):
        return "has native electrical type no_connect"
    return None
