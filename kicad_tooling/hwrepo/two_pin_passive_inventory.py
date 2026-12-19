"""Shared complete native inventory for supported fitted two-terminal passives."""

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_index,
)

SUPPORTED_PASSIVES = frozenset(
    {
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
)


@dataclass(frozen=True, slots=True)
class PassiveTerminalInventory:
    reference: str
    symbol: str
    value: str
    pins: tuple[str, str]
    nets: tuple[str | None, str | None]
    states: tuple[str, str]


def passive_terminal_inventory(observed: NetlistContract) -> tuple[PassiveTerminalInventory, ...]:
    """Exclude incomplete, ambiguous, contradictory and unfitted records."""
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
    references = {ref.casefold(): ref for ref in observed.components}
    findings: list[PassiveTerminalInventory] = []
    for ref in sorted(complete):
        symbol, component, numbers = symbols.get(ref), components.get(ref), inventories.get(ref)
        if (
            ref in dnp
            or symbol not in SUPPORTED_PASSIVES
            or component is None
            or numbers is None
            or len(numbers) != 2
            or len({n.casefold() for n in numbers}) != 2
        ):
            continue
        ordered = sorted(numbers, key=lambda n: (n.casefold(), n))
        keys = tuple(f"{ref}.{number}".casefold() for number in ordered)
        if any(types.get(key, "").casefold() != "passive" or key in ambiguous for key in keys):
            continue
        if any(key in assigned and key not in reliable for key in keys):
            continue
        original = references[ref]
        pins = (f"{original}.{ordered[0]}", f"{original}.{ordered[1]}")
        nets = (reliable.get(keys[0]), reliable.get(keys[1]))
        states = tuple(
            "connected"
            if key in reliable
            else "native_open"
            if key in explicit_open
            else "unassigned"
            for key in keys
        )
        assert symbol is not None
        findings.append(
            PassiveTerminalInventory(
                original, symbol, component.value, pins, nets, (states[0], states[1])
            )
        )
    return tuple(findings)
