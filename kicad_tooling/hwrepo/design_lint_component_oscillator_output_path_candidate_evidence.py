"""Source-bound candidate evidence for mapped oscillator output paths."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .oscillator_output_path_models import OscillatorOutputPathMap
from .oscillator_output_paths import (
    OscillatorOutputPathMismatch,
    oscillator_output_path_mismatches,
)

OSCILLATOR_OUTPUT_PATH_RULE_ID: DesignLintRuleId = "oscillator.output_load_path_mismatch"


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathScanEvidence:
    """One authored map, observed netlist, and the mismatches derived from them."""

    observed: NetlistContract
    path_map: OscillatorOutputPathMap
    mismatches: tuple[OscillatorOutputPathMismatch, ...] = field(init=False)
    map_sha256: Digest = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "mismatches",
            oscillator_output_path_mismatches(self.path_map, self.observed),
        )
        map_bytes = self.path_map.model_dump_json().encode("utf-8")
        object.__setattr__(self, "map_sha256", hashlib.sha256(map_bytes).hexdigest())


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathCandidateEvidence:
    """One path mismatch bound to the scan that produced it."""

    scan: OscillatorOutputPathScanEvidence
    mismatch: OscillatorOutputPathMismatch

    def __post_init__(self) -> None:
        if self.scan.mismatches.count(self.mismatch) != 1:
            raise ValueError("Oscillator candidate mismatch must come from its retained scan")


def project_oscillator_output_path_evidence(
    source: OscillatorOutputPathCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project one validated mismatch into the established candidate fields."""
    mismatch = source.mismatch
    return CandidateEvidenceProjection(
        rule_id=OSCILLATOR_OUTPUT_PATH_RULE_ID,
        evidence={
            "path_id": (mismatch.path_id,),
            "basis": (mismatch.basis,),
            "oscillator_output_pin": (mismatch.oscillator_output_pin,),
            "expected_topology": (mismatch.topology,),
            "load_pins": mismatch.load_pins,
            "series_resistor": (
                () if mismatch.series_resistor is None else (mismatch.series_resistor,)
            ),
            "map_sha256": (source.scan.map_sha256,),
            "issues": mismatch.issues,
        },
    )


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathCandidate(Candidate):
    """Candidate retaining the exact map/netlist scan behind its mismatch."""

    source_evidence: OscillatorOutputPathCandidateEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: OscillatorOutputPathCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> OscillatorOutputPathCandidate:
        projection = project_oscillator_output_path_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_oscillator_output_path_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Oscillator candidate must match its typed source projection")
