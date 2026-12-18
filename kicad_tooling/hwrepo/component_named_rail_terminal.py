"""Typed native terminal evidence shared by named-rail component reviews."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TypeAlias

from .component_rail_potentials import (
    RailPotential,
    connected_named_net_potential,
    fitted_rail_assignments,
)
from .model_primitives import NonEmptyText, Reference
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins

ComponentPinFunctionIndex: TypeAlias = Mapping[Reference, NonEmptyText]


def native_pin_function_index(observed: NetlistContract) -> ComponentPinFunctionIndex:
    """Return case-folded pin keys with their exact trimmed native function text."""
    return MappingProxyType(
        {
            pin.casefold(): function.strip()
            for pin, function in observed.pin_functions.items()
            if function.strip()
        }
    )


def normalized_pin_function_index(observed: NetlistContract) -> ComponentPinFunctionIndex:
    """Return case-folded pin keys and case-folded native function values."""
    native_functions = native_pin_function_index(observed)
    return MappingProxyType(
        {pin: function.casefold() for pin, function in native_functions.items()}
    )


@dataclass(frozen=True, slots=True)
class NamedRailTerminalEvidence:
    """One exact native terminal assignment and its conservative rail potential."""

    pin: str
    net: str
    potential: RailPotential

    def __post_init__(self) -> None:
        if not self.pin or not self.net:
            raise ValueError("Named-rail terminal evidence requires a pin and net")


def validate_named_rail_terminal(
    observed: NetlistContract,
    terminal: NamedRailTerminalEvidence,
    *,
    expected_pin: str,
) -> None:
    """Require a terminal record to match its current native role, net, and potential."""
    if terminal.pin.casefold() != expected_pin.casefold():
        raise ValueError("Terminal evidence pin must match its current native role")
    if terminal.pin.casefold() in native_open_pins(observed):
        raise ValueError("Terminal evidence cannot be explicitly unconnected")
    assignment = reliable_native_pin_assignments(observed).get(terminal.pin.casefold())
    if assignment != terminal.net:
        raise ValueError("Terminal evidence net must match its unique current native assignment")
    pins = observed.nets.get(terminal.net)
    if pins is None:
        raise ValueError("Terminal evidence requires a current native net")
    raw_functions = native_pin_function_index(observed)
    normalized_functions = normalized_pin_function_index(observed)
    # BJT/MOSFET projections use normalized role text; diode/capacitor reports
    # retain the native function spelling in their evidence strings.
    open_pins = native_open_pins(observed)
    native_assignments = fitted_rail_assignments(observed)
    current_potentials = (
        connected_named_net_potential(
            terminal.net, tuple(pins), raw_functions, open_pins, native_assignments
        ),
        connected_named_net_potential(
            terminal.net, tuple(pins), normalized_functions, open_pins, native_assignments
        ),
    )
    if terminal.potential not in current_potentials:
        raise ValueError("Terminal potential evidence must match the current native net")
