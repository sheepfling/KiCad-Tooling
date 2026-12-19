"""Reusable source-bound inventory of unassigned connector contacts."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType

from .connector_coverage_models import ConnectorMappedPinEvidenceByComponentPin
from .connector_return_pins import (
    UnconnectedGenericPowerInputConnectorPin,
    UnconnectedGenericPowerOutputConnectorPin,
    UnconnectedNamedConnectorPin,
    unconnected_generic_power_input_connector_pins,
    unconnected_generic_power_output_connector_pins,
    unconnected_named_connector_pins,
)
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

ConnectorOpenPin = (
    UnconnectedNamedConnectorPin
    | UnconnectedGenericPowerInputConnectorPin
    | UnconnectedGenericPowerOutputConnectorPin
)


@dataclass(frozen=True, slots=True)
class ConnectorOpenPinScan:
    """Retain one immutable source inventory for all open-contact candidates."""

    observed: NetlistContract
    declared_connectors: tuple[str, ...] = ()
    reviewed_pins: ConnectorMappedPinEvidenceByComponentPin | None = None
    pins: frozenset[ConnectorOpenPin] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        reviewed = MappingProxyType(dict(self.reviewed_pins or {}))
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "reviewed_pins", reviewed)
        pins: set[ConnectorOpenPin] = set(
            unconnected_named_connector_pins(observed, self.declared_connectors, reviewed)
        )
        pins.update(
            unconnected_generic_power_input_connector_pins(observed, self.declared_connectors)
        )
        pins.update(
            unconnected_generic_power_output_connector_pins(observed, self.declared_connectors)
        )
        object.__setattr__(self, "pins", frozenset(pins))
