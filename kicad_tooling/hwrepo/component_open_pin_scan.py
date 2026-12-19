"""Reusable source-bound inventory for open component power-pin findings."""

from __future__ import annotations

from dataclasses import dataclass, field

from .component_pin_patterns import (
    UnconnectedGenericPowerInputComponentPin,
    UnconnectedGenericPowerOutputComponentPin,
    UnconnectedNamedComponentPin,
    unconnected_generic_power_input_component_pins,
    unconnected_generic_power_output_component_pins,
    unconnected_named_component_pins,
)
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

ComponentOpenPin = (
    UnconnectedNamedComponentPin
    | UnconnectedGenericPowerInputComponentPin
    | UnconnectedGenericPowerOutputComponentPin
)


@dataclass(frozen=True, slots=True)
class ComponentOpenPinScan:
    """Scan once and reuse the exact source observations for candidate validation."""

    observed: NetlistContract
    declared_connectors: tuple[str, ...] = ()
    peer_outputs: frozenset[str] = frozenset()
    pins: frozenset[ComponentOpenPin] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "observed", snapshot_netlist(self.observed))
        excluded = {pin.casefold() for pin in self.peer_outputs}
        pins: set[ComponentOpenPin] = set(
            unconnected_named_component_pins(self.observed, self.declared_connectors)
        )
        pins.update(
            unconnected_generic_power_input_component_pins(self.observed, self.declared_connectors)
        )
        pins.update(
            pin
            for pin in unconnected_generic_power_output_component_pins(
                self.observed, self.declared_connectors
            )
            if pin.pin.casefold() not in excluded
        )
        object.__setattr__(self, "pins", frozenset(pins))
