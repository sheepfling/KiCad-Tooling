"""Bind IC rail decoupling review findings to native evidence."""

from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .power_decoupling import PowerRailCapacitorGap, ic_power_rails_without_fitted_capacitors


@dataclass(frozen=True, slots=True)
class PowerDecouplingEvidence:
    """A reproducible rail gap under the selected connector and capacitor scope."""

    observed: NetlistContract
    gap: PowerRailCapacitorGap
    declared_connector_references: tuple[str, ...] = ()
    mapped_capacitor_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject a gap that no longer matches the native netlist."""
        gaps = ic_power_rails_without_fitted_capacitors(
            self.observed,
            self.declared_connector_references,
            self.mapped_capacitor_references,
        )
        if self.gap not in gaps:
            raise ValueError("Power decoupling gap must match the current native netlist")
