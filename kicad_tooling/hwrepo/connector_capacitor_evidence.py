"""Bind connector-capacitor review findings to native evidence."""

from dataclasses import dataclass

from .net_dc_reference import ConnectorCapacitorOnlyNet, connector_capacitor_only_nets
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ConnectorCapacitorEvidence:
    """A reproducible connector-capacitor candidate under the selected scope."""

    observed: NetlistContract
    finding: ConnectorCapacitorOnlyNet
    declared_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject a finding that no longer matches the native netlist."""
        if self.finding not in connector_capacitor_only_nets(
            self.observed, self.declared_references
        ):
            raise ValueError("Connector capacitor evidence must match the current native netlist")
