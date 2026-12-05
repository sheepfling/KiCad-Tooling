"""Typed CAN termination sources and their stable finding projection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .can_termination_coverage_models import CanTerminationContractCoverageContext
from .can_termination_heuristics import (
    CanSignalPair,
    CanSingleLocalTermination,
    CanTerminationExcess,
    CanTerminationGap,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .resistor_paths import DirectResistor

CanTerminationCandidateEvidence: TypeAlias = (
    CanTerminationGap | CanTerminationExcess | CanSingleLocalTermination
)


@dataclass(frozen=True, slots=True)
class CanTerminationContractCoverageEvidence:
    """Source-bound bus, visible paths, and requirement state for coverage review."""

    bus: CanSignalPair
    terminations: tuple[DirectResistor, ...]
    coverage: CanTerminationContractCoverageContext


def project_can_termination_contract_coverage_evidence(
    source: CanTerminationContractCoverageEvidence,
) -> CandidateEvidenceProjection:
    """Project the exact native and project-authored sources into report evidence."""
    return CandidateEvidenceProjection(
        rule_id="bus.can_termination_contract_coverage",
        evidence={
            "ordered_bus_nets": (f"CANH={source.bus.high_net}", f"CANL={source.bus.low_net}"),
            "endpoint_pins": (*source.bus.high_pins, *source.bus.low_pins),
            "visible_terminations": tuple(
                f"{item.reference}={item.resistance_ohms:.6g} Ω" for item in source.terminations
            ),
            "electrical_requirements_status": (source.coverage.status,),
            "electrical_requirements_path": (source.coverage.source_path or "not-configured",),
            "electrical_requirements_sha256": (source.coverage.source_sha256 or "not-available",),
            "electrical_requirements_decision": (source.coverage.decision_reason or "none",),
            "native_netlist_sha256": (source.coverage.netlist_sha256,),
        },
    )


@dataclass(frozen=True, slots=True)
class CanTerminationContractCoverageCandidate(Candidate):
    """Coverage prompt retaining its typed bus and source authority."""

    source_evidence: CanTerminationContractCoverageEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_can_termination_contract_coverage_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("CAN coverage candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("CAN coverage evidence must match its typed source projection")

    @classmethod
    def from_source_evidence(
        cls,
        *,
        source_evidence: CanTerminationContractCoverageEvidence,
        subject: str,
        message: str,
    ) -> CanTerminationContractCoverageCandidate:
        projection = project_can_termination_contract_coverage_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )


def project_can_termination_evidence(
    source: CanTerminationCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project a CAN termination scan record to the existing report fields."""
    if isinstance(source, CanTerminationGap):
        return CandidateEvidenceProjection(
            rule_id="bus.can_missing_termination",
            evidence={
                "CANH": (source.high_net,),
                "CANL": (source.low_net,),
                "pins": (*source.high_pins, *source.low_pins),
                "termination": (),
            },
        )
    if isinstance(source, CanSingleLocalTermination):
        return CandidateEvidenceProjection(
            rule_id="bus.can_single_local_termination",
            evidence={
                "CANH": (source.high_net,),
                "CANL": (source.low_net,),
                "pins": (*source.high_pins, *source.low_pins),
                "endpoint_components": source.endpoint_references,
                "terminations": (
                    f"{source.termination.reference}={source.termination.resistance_ohms:g} Ω",
                ),
            },
        )
    terminations = tuple(
        f"{item.reference}={item.resistance_ohms:g} Ω" for item in source.terminations
    )
    return CandidateEvidenceProjection(
        rule_id="bus.can_excess_termination",
        evidence={
            "CANH": (source.high_net,),
            "CANL": (source.low_net,),
            "pins": (*source.high_pins, *source.low_pins),
            "terminations": terminations,
        },
    )


@dataclass(frozen=True, slots=True)
class CanTerminationCandidate(Candidate):
    """Internal CAN termination finding retaining its heuristic source record."""

    source_evidence: CanTerminationCandidateEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: CanTerminationCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> CanTerminationCandidate:
        projection = project_can_termination_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_can_termination_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("CAN termination candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("CAN termination evidence must match its typed source projection")
