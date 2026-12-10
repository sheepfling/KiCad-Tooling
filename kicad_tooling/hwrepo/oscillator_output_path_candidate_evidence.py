"""Typed source evidence and report projection for oscillator output findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .oscillator_output_path_models import (
    OscillatorOutputPathMap,
    oscillator_output_path_map_sha256,
)
from .oscillator_output_paths import OscillatorOutputPathMismatch

RULE_ID: DesignLintRuleId = "oscillator.output_load_path_mismatch"
REVIEW_MESSAGE = (
    "The source-bound native netlist differs from the project-authored oscillator "
    "output path. Review the mapped module pin, fitted load pins, and any required "
    "series resistor and value range. This check does not assert that every clock "
    "output needs a resistor or establish signal integrity."
)


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathCandidateSource:
    """Retain authored topology, its computed mismatch, and native source identity."""

    path_map: OscillatorOutputPathMap
    mismatch: OscillatorOutputPathMismatch
    netlist_sha256: Digest | None

    def __post_init__(self) -> None:
        requirement = next(
            (item for item in self.path_map.paths if item.id == self.mismatch.path_id),
            None,
        )
        if requirement is None:
            raise ValueError("Oscillator mismatch must belong to the retained authored map")
        expected_load_pins = tuple(
            sorted((item.pin for item in requirement.load_pins), key=str.casefold)
        )
        expected_resistor = (
            None if requirement.series_resistor is None else requirement.series_resistor.reference
        )
        if (
            self.mismatch.basis != requirement.basis
            or self.mismatch.oscillator_output_pin != requirement.output_pin
            or self.mismatch.topology != requirement.topology
            or self.mismatch.load_pins != expected_load_pins
            or self.mismatch.series_resistor != expected_resistor
            or not self.mismatch.issues
        ):
            raise ValueError("Oscillator mismatch fields must match the retained map requirement")
        if self.netlist_sha256 is not None and (
            len(self.netlist_sha256) != 64
            or any(character not in "0123456789abcdef" for character in self.netlist_sha256)
        ):
            raise ValueError("Oscillator candidate netlist identity must be a lowercase SHA-256")

    @property
    def map_sha256(self) -> str:
        """Digest the exact authored map retained by this finding."""
        return oscillator_output_path_map_sha256(self.path_map)


def project_oscillator_output_path_candidate(
    source: OscillatorOutputPathCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the established report fields from the retained source records."""
    mismatch = source.mismatch
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "path_id": (mismatch.path_id,),
            "basis": (mismatch.basis,),
            "oscillator_output_pin": (mismatch.oscillator_output_pin,),
            "expected_topology": (mismatch.topology,),
            "load_pins": mismatch.load_pins,
            "series_resistor": (
                () if mismatch.series_resistor is None else (mismatch.series_resistor,)
            ),
            "map_sha256": (source.map_sha256,),
            "issues": mismatch.issues,
        },
    )


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathCandidate(Candidate):
    """Finding whose identity and report fields are checked against its source."""

    source_evidence: OscillatorOutputPathCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: OscillatorOutputPathCandidateSource,
    ) -> OscillatorOutputPathCandidate:
        projection = project_oscillator_output_path_candidate(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=f"{source_evidence.mismatch.path_id}: mapped oscillator output path differs",
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_oscillator_output_path_candidate(self.source_evidence)
        expected_subject = (
            f"{self.source_evidence.mismatch.path_id}: mapped oscillator output path differs"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("Oscillator candidate must match its retained source projection")
