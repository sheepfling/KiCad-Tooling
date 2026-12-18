"""Check an authored series-diode direction against native terminal functions."""

from .component_diode_symbols import diode_terminal_numbers
from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathElementRequirement


def diode_direction_issues(
    element: PowerPathElementRequirement, observed: NetlistContract
) -> tuple[str, ...]:
    """Require the authored entry side to match the native diode terminal role."""
    if element.entry_diode_role is None:
        return ()
    inventories = [
        numbers
        for ref, numbers in observed.component_pin_numbers.items()
        if ref.casefold() == element.reference.casefold()
    ]
    symbols = [
        symbol
        for ref, symbol in observed.component_symbols.items()
        if ref.casefold() == element.reference.casefold()
    ]
    roles = (
        diode_terminal_numbers(
            element.reference, symbols[0], inventories[0], observed.pin_functions
        )
        if len(symbols) == len(inventories) == 1 and symbols[0] == element.symbol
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
