"""Check native symbol inventory completeness for scoped pin relationships."""

from collections import Counter

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract


def incomplete_symbol_references(
    observed: NetlistContract, references: tuple[str, ...]
) -> tuple[str, ...]:
    """Return references lacking a unique, explicitly complete native inventory."""
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    complete = Counter(ref.casefold() for ref in observed.complete_symbol_inventories)
    return tuple(
        sorted(
            ref
            for ref in set(references)
            if ref.casefold() not in components
            or ref.casefold() not in symbols
            or complete[ref.casefold()] != 1
            or (numbers := inventories.get(ref.casefold())) is None
            or not numbers
            or len({number.casefold() for number in numbers}) != len(numbers)
        )
    )


def incomplete_symbol_pins(observed: NetlistContract, pins: tuple[str, ...]) -> tuple[str, ...]:
    """Return pins not established by a complete native symbol inventory."""
    references = tuple(pin.rpartition(".")[0] for pin in pins)
    incomplete = {ref.casefold() for ref in incomplete_symbol_references(observed, references)}
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    return tuple(
        sorted(
            pin
            for pin in pins
            if (ref := pin.rpartition(".")[0].casefold()) in incomplete
            or pin.rpartition(".")[2].casefold()
            not in {number.casefold() for number in inventories.get(ref, ())}
        )
    )
