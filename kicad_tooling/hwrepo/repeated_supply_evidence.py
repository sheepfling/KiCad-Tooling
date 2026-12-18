"""Bind repeated supply-pin findings to native source evidence."""

from dataclasses import dataclass

from .component_pin_patterns import (
    RepeatedComponentSupplyPins,
    component_supply_pins_on_different_nets,
)
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class RepeatedSupplyEvidence:
    """A reproducible repeated-supply finding under the selected scope."""

    observed: NetlistContract
    split: RepeatedComponentSupplyPins
    declared_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the split to match the current native scan."""
        if self.split not in component_supply_pins_on_different_nets(
            self.observed, self.declared_references
        ):
            raise ValueError("Repeated supply evidence must match the current native netlist")
