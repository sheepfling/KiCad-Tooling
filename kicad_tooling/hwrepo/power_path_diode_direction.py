"""Check an authored series-diode direction against native terminal functions."""

from .casefold_mapping_lookup import casefolded_unique_index, lookup_unique_casefold
from .component_diode_symbols import diode_terminal_numbers
from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathElementRequirement


def diode_direction_issues(
    element: PowerPathElementRequirement, observed: NetlistContract
) -> tuple[str, ...]:
    """Require the authored entry side to match the native diode terminal role."""
    if element.entry_diode_role is None:
        return ()
    inventory = lookup_unique_casefold(observed.component_pin_numbers, element.reference)
    symbol = lookup_unique_casefold(observed.component_symbols, element.reference)
    functions = casefolded_unique_index(observed.pin_functions)
    roles = (
        diode_terminal_numbers(element.reference, symbol, inventory, functions)
        if inventory is not None and symbol is not None and symbol == element.symbol
        else None
    )
    if roles is None:
        return (f"{element.reference} native diode terminal roles are unavailable or ambiguous",)
    entry = f"{element.reference}.{roles.anode if element.entry_diode_role == 'anode' else roles.cathode}"
    exit_pin = f"{element.reference}.{roles.cathode if element.entry_diode_role == 'anode' else roles.anode}"
    if (element.side_a_pin.casefold(), element.side_b_pin.casefold()) != (
        entry.casefold(),
        exit_pin.casefold(),
    ):
        detail = (
            f"{element.reference} diode direction differs: entry {element.side_a_pin} "
            f"must be {element.entry_diode_role} ({entry}); exit must be {exit_pin}"
        )
        return (detail,)
    return ()
