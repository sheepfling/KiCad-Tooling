"""Stable typed inputs for I2C pull-up theme evaluation."""

from __future__ import annotations

from dataclasses import dataclass

from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class I2cPullupSnifferInput:
    """Native observed topology and source-bound project intent for I2C review."""

    observed: NetlistContract
    coverage: I2cPullupHeuristicCoverage
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None

    @classmethod
    def from_legacy_arguments(
        cls,
        observed: NetlistContract,
        coverage: I2cPullupHeuristicCoverage | None,
        *,
        electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None,
    ) -> I2cPullupSnifferInput:
        """Normalize pre-typed callers to an explicit not-configured state."""
        return cls(
            observed=observed,
            coverage=coverage or I2cPullupHeuristicCoverage(status="NOT_CONFIGURED"),
            electrical_contract_source_identity=electrical_contract_source_identity,
        )

    def require_resolved_coverage(self, coverage: I2cPullupHeuristicCoverage) -> None:
        """Keep I2C pull-up candidates on the resolved report admitted for evaluation."""
        if self.coverage != coverage:
            raise ValueError("I2C pull-up candidates must use resolved heuristic coverage")
