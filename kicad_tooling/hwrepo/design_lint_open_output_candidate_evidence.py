"""Typed evidence and stable finding projection for open-output bias review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Identifier, NetName, Reference
from .open_drain_heuristics import OpenOutputBiasGap


@dataclass(frozen=True, slots=True)
class OpenOutputBiasGapCandidateSource:
    """Compact observations used to report one open-output bias gap."""

    net: NetName
    bias: Literal["pull_up", "pull_down"]
    output_pins: tuple[Reference, ...]
    input_pins: tuple[Reference, ...]
    visible_resistors: tuple[Identifier, ...]


OpenOutputBiasCandidateEvidence: TypeAlias = OpenOutputBiasGap | OpenOutputBiasGapCandidateSource


def open_output_expected_bias_description(source: OpenOutputBiasCandidateEvidence) -> str:
    """Describe the rail direction the existing open-output rule reports."""
    return (
        "pull-up to a recognized positive rail"
        if source.bias == "pull_up"
        else "pull-down to a recognized return"
    )


def project_open_output_bias_evidence(
    source: OpenOutputBiasCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project one open-output source record into the established finding fields."""
    return CandidateEvidenceProjection(
        rule_id=(
            "signal.open_collector_input_without_visible_bias"
            if source.bias == "pull_up"
            else "signal.open_emitter_input_without_visible_bias"
        ),
        evidence={
            "net": (source.net,),
            "expected_bias": (open_output_expected_bias_description(source),),
            "open_output_pins": source.output_pins,
            "input_pins": source.input_pins,
            "visible_resistors_on_signal_net": source.visible_resistors,
        },
    )


@dataclass(frozen=True, slots=True)
class OpenOutputBiasCandidate(Candidate):
    """Open-output finding retaining its typed heuristic source."""

    source_evidence: OpenOutputBiasCandidateEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: OpenOutputBiasCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> OpenOutputBiasCandidate:
        projection = project_open_output_bias_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_open_output_bias_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Open-output candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Open-output finding must match its typed source projection")


def open_output_bias_candidate_from_source_evidence(
    source: OpenOutputBiasCandidateEvidence,
) -> OpenOutputBiasCandidate:
    """Build the stable review prompt for one open-output bias gap."""
    output_kind = "open-collector" if source.bias == "pull_up" else "open-emitter"
    bias_description = open_output_expected_bias_description(source)
    return OpenOutputBiasCandidate.from_source_evidence(
        source,
        subject=f"{source.net}: {output_kind} signal has no visible local bias resistor",
        message=(
            f"This assigned net joins a native {output_kind} output pin and a native input, "
            f"but no fitted conventional resistor is visible for the expected {bias_description}. "
            "Review whether an internal or off-board bias, or another topology, establishes "
            "the intended state and whether a local resistor is required. This prompt does "
            "not establish that a resistor is required or that any visible resistor has a "
            "suitable value."
        ),
    )
