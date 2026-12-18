"""Verify observed native states for strict connector inventories."""

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index
from .pin_complete_inventory import incomplete_symbol_references


def connector_inventory_state_issues(observed: NetlistContract, reference: str) -> tuple[str, ...]:
    """Require each inventoried pin to have an assignment or explicit native open."""
    if incomplete_symbol_references(observed, (f"{reference}.1",)):
        return ("Native connector symbol inventory is not explicitly complete",)
    numbers = next(
        numbers
        for ref, numbers in observed.component_pin_numbers.items()
        if ref.casefold() == reference.casefold()
    )
    known = set(netlist_pin_net_index(observed)) | native_open_pins(observed)
    unknown = sorted(
        number for number in numbers if f"{reference}.{number}".casefold() not in known
    )
    declared = {f"{reference}.{number}".casefold() for number in numbers}
    observed_extra = sorted(
        pin
        for pin in known
        if pin.rpartition(".")[0] == reference.casefold() and pin not in declared
    )
    issues: list[str] = []
    if unknown:
        issues.append(f"Native connector pin states are unobserved: {tuple(unknown)}")
    if observed_extra:
        issues.append(
            f"Native connector pin states exceed the symbol inventory: {tuple(observed_extra)}"
        )
    return tuple(issues)
