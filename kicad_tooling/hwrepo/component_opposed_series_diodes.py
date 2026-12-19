"""Identify fitted diode pairs with a private, like-terminal series junction."""

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .component_diode_symbols import diode_terminal_numbers
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class OpposedSeriesDiodes:
    references: tuple[str, str]
    symbols: tuple[str, str]
    junction_pins: tuple[str, str]
    outer_pins: tuple[str, str]
    junction_role: str
    junction: str
    outer_nets: tuple[str, str]


def opposed_series_diodes(observed: NetlistContract) -> tuple[OpposedSeriesDiodes, ...]:
    """Find common-anode or common-cathode pairs at a two-pin native junction."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = {ref.casefold() for ref in observed.components}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    terminals: dict[str, tuple[str, str, str, str]] = {}
    for ref, symbol in sorted(observed.component_symbols.items()):
        key = ref.casefold()
        if key not in components or key in dnp or key not in complete or symbols.get(key) != symbol:
            continue
        roles = diode_terminal_numbers(
            ref, symbol, inventories.get(key, ()), observed.pin_functions
        )
        if roles is None:
            continue
        a, k = f"{ref}.{roles.anode}", f"{ref}.{roles.cathode}"
        an, kn = assignments.get(a.casefold()), assignments.get(k.casefold())
        if an is None or kn is None or an == kn:
            continue
        terminals[a.casefold()] = (ref, symbol, k, "A")
        terminals[k.casefold()] = (ref, symbol, a, "K")

    findings: list[OpposedSeriesDiodes] = []
    for junction, native_pins in sorted(observed.nets.items()):
        pins = tuple(pin.casefold() for pin in native_pins)
        if (
            len(pins) != 2
            or len(set(pins)) != 2
            or any(pin not in terminals or assignments.get(pin) != junction for pin in pins)
        ):
            continue
        first_pin, second_pin = sorted(pins)
        first, second = terminals[first_pin], terminals[second_pin]
        if first[0] == second[0] or first[3] != second[3]:
            continue
        outer = (assignments[first[2].casefold()], assignments[second[2].casefold()])
        if outer[0] == outer[1]:
            continue
        findings.append(
            OpposedSeriesDiodes(
                (first[0], second[0]),
                (first[1], second[1]),
                (first_pin, second_pin),
                (first[2], second[2]),
                first[3],
                junction,
                outer,
            )
        )
    return tuple(findings)
