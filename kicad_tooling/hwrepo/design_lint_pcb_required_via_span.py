"""Bind required via-span findings to native inventory and authored scope."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_pcb_unavailable_geometry import (
    UnavailablePcbGeometryCandidate,
    unavailable_pcb_via_candidate,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_required_via_span import (
    PcbRequiredViaSpan,
    PcbRequiredViaSpanMap,
    missing_required_via_spans,
)

RULE_ID: Literal["pcb.required_via_span_missing"] = "pcb.required_via_span_missing"


@dataclass(frozen=True, slots=True)
class RequiredViaSpanScan:
    source: PcbGeometrySourceEvidence
    requirements: PcbRequiredViaSpanMap
    missing: tuple[tuple[PcbRequiredViaSpan, tuple[PcbViaObservation, ...]], ...] = field(
        init=False
    )

    def __post_init__(self) -> None:
        if self.source.snapshot.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Required via span needs a reviewed KiCad version")
        if self.source.board_sha256 != self.source.snapshot.board_sha256:
            raise ValueError("Required via span board differs from native evidence")
        object.__setattr__(
            self, "missing", missing_required_via_spans(self.source.snapshot, self.requirements)
        )


@dataclass(frozen=True, slots=True)
class RequiredViaSpanEvidence:
    scan: RequiredViaSpanScan
    requirement: PcbRequiredViaSpan
    observed: tuple[PcbViaObservation, ...]

    def __post_init__(self) -> None:
        if (self.requirement, self.observed) not in self.scan.missing:
            raise ValueError("Required via span must match source evidence")


def _projection(source: RequiredViaSpanEvidence) -> CandidateEvidenceProjection:
    from .evidence import digest_bytes

    evidence, req = source.scan.source, source.requirement
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "board_path": (evidence.board_path,),
            "board_sha256": (evidence.board_sha256,),
            "snapshot_sha256": (evidence.snapshot_sha256,),
            "probe_sha256": (evidence.probe_sha256,),
            "kicad_version": (evidence.snapshot.kicad_version,),
            "image": (evidence.snapshot.image,),
            "requirement_sha256": (
                digest_bytes(source.scan.requirements.model_dump_json().encode()),
            ),
            "requirement_id": (req.id,),
            "requirement_basis": (req.basis,),
            "net": (req.net,),
            "span": (req.kind, req.start_layer, req.end_layer),
            "minimum_count": (str(req.minimum_count),),
            "observed_via_ids": tuple(v.id for v in source.observed),
        },
    )


def _subject(source: RequiredViaSpanEvidence) -> str:
    return f"{source.scan.source.board_path}#required-via-span {source.requirement.id}"


def _message(source: RequiredViaSpanEvidence) -> str:
    return (
        f"Native via inventory has {len(source.observed)} matching instances for "
        f"{source.requirement.id}; the project requires {source.requirement.minimum_count}. "
        "Review the mapped layer transition."
    )


@dataclass(frozen=True, slots=True)
class RequiredViaSpanCandidate(Candidate):
    source_evidence: RequiredViaSpanEvidence

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )


def required_via_span_candidates(
    source: PcbGeometrySourceEvidence, requirements: PcbRequiredViaSpanMap
) -> tuple[RequiredViaSpanCandidate, ...]:
    """Project missing required spans in stable requirement order."""
    scan = RequiredViaSpanScan(source, requirements)
    result: list[RequiredViaSpanCandidate] = []
    for requirement, observed in scan.missing:
        evidence = RequiredViaSpanEvidence(scan, requirement, observed)
        result.append(
            RequiredViaSpanCandidate(
                RULE_ID,
                _subject(evidence),
                _message(evidence),
                _projection(evidence).evidence,
                evidence,
            )
        )
    return tuple(result)


def unavailable_required_via_span_candidate(
    board: str, issue: str, board_hash: str | None
) -> UnavailablePcbGeometryCandidate:
    """Preserve missing native evidence for the configured span review."""
    return unavailable_pcb_via_candidate(RULE_ID, "span", board, issue, board_hash, "via")
