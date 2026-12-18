"""Validate native symbol inventory evidence for reviewed ground pins."""

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_references


def incomplete_ground_pins(observed: NetlistContract, pins: tuple[str, ...]) -> tuple[str, ...]:
    """Return ground pins without complete, matching native symbol inventory."""
    incomplete = {ref.casefold() for ref in incomplete_symbol_references(observed, pins)}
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
