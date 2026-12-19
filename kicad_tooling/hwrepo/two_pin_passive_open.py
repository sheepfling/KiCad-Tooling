"""Review fitted two-terminal passives with one unassigned native pin."""

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_index,
)


@dataclass(frozen=True, slots=True)
class OpenPassive:
    reference: str
    symbol: str
    value: str
    connected_pin: str
    connected_net: str
    open_pin: str
    open_state: str


def open_two_pin_passives(observed: NetlistContract) -> tuple[OpenPassive, ...]:
    """Review one-open passives with complete, unique native pin evidence.

    An absent assignment is distinguished from a native explicit open.
    A deliberately open terminal remains a valid possibility.
    """
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    types = casefolded_unique_index(observed.pin_electrical_types)
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    reliable = reliable_native_pin_assignments(observed)
    assigned = netlist_pin_net_index(observed)
    explicit_open = native_open_pins(observed)
    ambiguous = ambiguous_native_pin_spellings(observed)
    findings: list[OpenPassive] = []
    for ref in sorted(complete):
        symbol = symbols.get(ref)
        component = components.get(ref)
        numbers = inventories.get(ref)
        if (
            ref in dnp
            or symbol is None
            or component is None
            or numbers is None
            or len(numbers) != 2
            or len({n.casefold() for n in numbers}) != 2
            or symbol
            not in {
                "Device:R",
                "Device:R_US",
                "Device:C",
                "Device:C_Polarized",
                "Device:C_Polarized_US",
                "Device:L",
                "Device:L_Small",
                "Device:Fuse",
                "Device:Polyfuse",
                "Device:FerriteBead",
            }
        ):
            continue
        ordered = sorted(numbers, key=lambda n: (n.casefold(), n))
        pins = tuple(f"{ref}.{number}".casefold() for number in ordered)
        if any(types.get(pin, "").casefold() != "passive" or pin in ambiguous for pin in pins):
            continue
        connected = [i for i, pin in enumerate(pins) if pin in reliable]
        if len(connected) != 1:
            continue
        ci = connected[0]
        oi = 1 - ci
        if pins[oi] in assigned and pins[oi] not in explicit_open:
            continue
        # A pin simultaneously assigned and explicitly open is contradictory.
        if pins[oi] in assigned and pins[oi] in explicit_open:
            continue
        original_ref = next(key for key in observed.components if key.casefold() == ref)
        findings.append(
            OpenPassive(
                original_ref,
                symbol,
                component.value,
                f"{original_ref}.{ordered[ci]}",
                reliable[pins[ci]],
                f"{original_ref}.{ordered[oi]}",
                "native_open" if pins[oi] in explicit_open else "unassigned",
            )
        )
    return tuple(findings)
