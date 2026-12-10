"""Typed inputs owned by the design-lint control candidate theme."""

from __future__ import annotations

from dataclasses import dataclass

from .control_input_models import ControlInputBiasHeuristicCoverage
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ControlCandidateInputs:
    """One native observation and the resolved control-bias coverage for it."""

    observed: NetlistContract
    input_bias_coverage: ControlInputBiasHeuristicCoverage
    netlist_sha256: Digest | None = None
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None

    @classmethod
    def from_legacy_arguments(
        cls,
        observed: NetlistContract,
        coverage: ControlInputBiasHeuristicCoverage | None,
        *,
        netlist_sha256: Digest | None = None,
        electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None,
    ) -> ControlCandidateInputs:
        return cls(
            observed,
            coverage or ControlInputBiasHeuristicCoverage(),
            netlist_sha256,
            electrical_contract_source_identity,
        )

    def require_resolved_coverage(
        self,
        coverage: ControlInputBiasHeuristicCoverage,
    ) -> None:
        """Keep control candidates on the resolved report admitted for evaluation."""
        if self.input_bias_coverage != coverage:
            raise ValueError("Control candidates must use the resolved control-bias coverage")
