"""Bind power source-path review findings to their native input."""

from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .power_pin_paths import PowerInputSourcePathGap, power_inputs_without_supported_source_paths


@dataclass(frozen=True, slots=True)
class PowerSourcePathEvidence:
    """A source-path gap reproducible under the selected project scope."""

    observed: NetlistContract
    gap: PowerInputSourcePathGap
    covered_input_pins: frozenset[str] = frozenset()
    declared_connector_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject a gap that does not reproduce from the retained native evidence."""
        gaps = power_inputs_without_supported_source_paths(
            self.observed,
            covered_input_pins=self.covered_input_pins,
            declared_connector_references=self.declared_connector_references,
        )
        if self.gap not in gaps:
            raise ValueError("Power source-path gap must match the current native netlist")
