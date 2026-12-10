"""Typed control-input sources and their stable finding projection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

from .control_input_inventory import (
    ControlInputBiasGap,
    UnconnectedControlInput,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import NetName, NonEmptyText, Reference

ControlInputFamily = Literal["reset", "enable", "boot/strap"]


@dataclass(frozen=True, slots=True)
class UnconnectedControlInputCandidateSource:
    """Projection facts for one unconnected control pin, without the full netlist."""

    pin: Reference
    function: NonEmptyText
    family: ControlInputFamily
    electrical_type: NonEmptyText


@dataclass(frozen=True, slots=True)
class ConnectedControlInputCandidateSource:
    """Projection facts for one connected control pin in a bias-gap finding."""

    pin: Reference
    function: NonEmptyText
    family: ControlInputFamily
    electrical_type: NonEmptyText
    net: NetName


@dataclass(frozen=True, slots=True)
class ControlInputBiasGapCandidateSource:
    """Compact observations used to report one connected control-bias gap."""

    net: NetName
    controls: tuple[ConnectedControlInputCandidateSource, ...]
    output_capable_peers: tuple[Reference, ...]


ControlCandidateEvidence: TypeAlias = (
    UnconnectedControlInput
    | ControlInputBiasGap
    | UnconnectedControlInputCandidateSource
    | ControlInputBiasGapCandidateSource
)


def project_control_candidate_evidence(
    source: ControlCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project one typed scan record to the established report fields."""
    match source:
        case (UnconnectedControlInput() | UnconnectedControlInputCandidateSource()) as control:
            return CandidateEvidenceProjection(
                rule_id="control.unconnected_control_input",
                evidence={
                    control.pin: (),
                    "function": (control.function,),
                    "family": (control.family,),
                    "electrical_type": (control.electrical_type,),
                },
            )
        case (ControlInputBiasGap() | ControlInputBiasGapCandidateSource()) as gap:
            controls = tuple(
                f"{control.pin}: {control.function} ({control.family}, {control.electrical_type})"
                for control in gap.controls
            )
            return CandidateEvidenceProjection(
                rule_id="control.connected_control_input_without_visible_bias",
                evidence={
                    "net": (gap.net,),
                    "control_inputs": controls,
                    "output_capable_peers": gap.output_capable_peers,
                },
            )


@dataclass(frozen=True, slots=True)
class ControlCandidate(Candidate):
    """Internal control finding retaining its typed scan source."""

    source_evidence: ControlCandidateEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ControlCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> ControlCandidate:
        projection = project_control_candidate_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_control_candidate_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Control candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Control finding evidence must match its typed source projection")


def control_candidate_from_source_evidence(
    source: ControlCandidateEvidence,
) -> ControlCandidate:
    """Build the stable subject, prompt, and evidence for one typed control observation."""
    match source:
        case (UnconnectedControlInput() | UnconnectedControlInputCandidateSource()) as control:
            return ControlCandidate.from_source_evidence(
                control,
                subject=f"{control.pin}: {control.function}",
                message=(
                    f"This recognized {control.family} input pin has no net assignment. Review "
                    "whether it is intentionally unused, handled by internal/off-board "
                    "circuitry, or missing a connection."
                ),
            )
        case (ControlInputBiasGap() | ControlInputBiasGapCandidateSource()) as gap:
            return ControlCandidate.from_source_evidence(
                gap,
                subject=f"{gap.net}: connected control input has no visible rail resistor path",
                message=(
                    "This assigned net contains a recognized reset, enable, or boot/strap input, "
                    "but no fitted conventional resistor path is visible directly or through "
                    "an unbranched series chain to a recognized positive or return net. Review "
                    "whether an internal or off-board bias, a connected driver, or another "
                    "topology establishes the intended state, and whether a local path is "
                    "required. This finding does not establish that a resistor is required."
                ),
            )
