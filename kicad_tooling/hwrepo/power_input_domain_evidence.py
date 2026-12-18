"""Bind split-supply review findings to their native netlist."""

from dataclasses import dataclass

from .component_power_input_domains import (
    SplitPowerInputDomains,
    same_voltage_power_inputs_on_different_nets,
)
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class PowerInputDomainEvidence:
    """A reproducible split-supply candidate."""

    observed: NetlistContract
    split: SplitPowerInputDomains

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the split to match the current native scan."""
        if self.split not in same_voltage_power_inputs_on_different_nets(self.observed):
            raise ValueError("Split power input evidence must match the current native netlist")
