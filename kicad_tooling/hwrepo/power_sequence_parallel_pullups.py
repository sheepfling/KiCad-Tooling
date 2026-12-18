"""Identify direct native resistor branches on a reviewed power-good net."""

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


def other_power_good_resistor_branches(
    observed: NetlistContract, reference: str, signal: str
) -> tuple[tuple[str, str], ...]:
    """Return other fitted Device:R parts and their opposite net, regardless of value."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    dnp = {item.casefold() for item in observed.dnp_components}
    reliable = reliable_native_pin_assignments(observed)
    matches: list[tuple[str, str]] = []
    for candidate in observed.components:
        key = candidate.casefold()
        numbers = inventories.get(key, ())
        if (
            key == reference.casefold()
            or key in dnp
            or symbols.get(key, "").casefold() != "device:r"
        ):
            continue
        if len(numbers) != 2:
            continue
        first, second = (reliable.get(f"{key}.{number}".casefold()) for number in numbers)
        if first is None or second is None or first == second:
            continue
        if signal in (first, second):
            matches.append((candidate, second if first == signal else first))
    return tuple(sorted(matches, key=lambda item: item[0].casefold()))
