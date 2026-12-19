"""Bind placed microvia diameter findings to native geometry and project policy."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_placed_microvia_diameter import PcbPlacedMicroviaDiameterMap, undersized_placed_microvias

RULE_ID: Literal["pcb.placed_microvia_diameter_below_minimum"] = (
    "pcb.placed_microvia_diameter_below_minimum"
)


@dataclass(frozen=True, slots=True)
class PlacedMicroviaDiameterScan:
    """One exact native snapshot and its independently authored limit."""

    source: PcbGeometrySourceEvidence
    requirement: PcbPlacedMicroviaDiameterMap
    members: frozenset[PcbViaObservation] = field(init=False)

    def __post_init__(self) -> None:
        if self.source.snapshot.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Placed microvia evidence requires a reviewed KiCad version")
        if self.source.board_sha256 != self.source.snapshot.board_sha256:
            raise ValueError("Placed microvia board differs from native evidence")
        object.__setattr__(
            self,
            "members",
            frozenset(undersized_placed_microvias(self.source.snapshot, self.requirement)),
        )


@dataclass(frozen=True, slots=True)
class PlacedMicroviaDiameterEvidence:
    scan: PlacedMicroviaDiameterScan
    via: PcbViaObservation

    def __post_init__(self) -> None:
        if self.via not in self.scan.members:
            raise ValueError("Placed microvia must match source evidence")


def _projection(source: PlacedMicroviaDiameterEvidence) -> CandidateEvidenceProjection:
    from .evidence import digest_bytes

    scan, via = source.scan, source.via
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "board_path": (scan.source.board_path,),
            "board_sha256": (scan.source.board_sha256,),
            "snapshot_sha256": (scan.source.snapshot_sha256,),
            "probe_sha256": (scan.source.probe_sha256,),
            "kicad_version": (scan.source.snapshot.kicad_version,),
            "image": (scan.source.snapshot.image,),
            "requirement_sha256": (
                digest_bytes(scan.requirement.model_dump_json().encode("utf-8")),
            ),
            "requirement_basis": (scan.requirement.basis,),
            "minimum_diameter_nm": (str(scan.requirement.minimum_diameter_nm),),
            "via_id": (via.id,),
            "via_layer_widths_nm": tuple(f"{w.layer}:{w.diameter_nm}" for w in via.layer_widths),
        },
    )


def _subject(source: PlacedMicroviaDiameterEvidence) -> str:
    return f"{source.scan.source.board_path}#microvia {source.via.id}"


def _message(source: PlacedMicroviaDiameterEvidence) -> str:
    return (
        "A placed microvia has a copper diameter below the project-authored minimum "
        f"({source.scan.requirement.minimum_diameter_nm} nm) on at least one layer. "
        "Review the via geometry and fabrication process."
    )


@dataclass(frozen=True, slots=True)
class PlacedMicroviaDiameterCandidate(Candidate):
    source_evidence: PlacedMicroviaDiameterEvidence

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )


def placed_microvia_diameter_candidates(
    source: PcbGeometrySourceEvidence, requirement: PcbPlacedMicroviaDiameterMap
) -> tuple[PlacedMicroviaDiameterCandidate, ...]:
    """Project deterministic findings in stable via identity order."""
    scan = PlacedMicroviaDiameterScan(source, requirement)
    result: list[PlacedMicroviaDiameterCandidate] = []
    for via in sorted(scan.members, key=lambda item: item.id):
        evidence = PlacedMicroviaDiameterEvidence(scan, via)
        projection = _projection(evidence)
        result.append(
            PlacedMicroviaDiameterCandidate(
                projection.rule_id,
                _subject(evidence),
                _message(evidence),
                projection.evidence,
                evidence,
            )
        )
    return tuple(result)


@dataclass(frozen=True, slots=True)
class UnavailablePlacedMicroviaDiameterEvidence:
    board_path: str
    issue: str
    board_sha256: str | None

    def __post_init__(self) -> None:
        if not self.board_path or not self.issue:
            raise ValueError("Unavailable microvia evidence requires a board and issue")


@dataclass(frozen=True, slots=True)
class UnavailablePlacedMicroviaDiameterCandidate(Candidate):
    source_evidence: UnavailablePlacedMicroviaDiameterEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        source = self.source_evidence
        expected = {"board_path": (source.board_path,), "issue": (source.issue,)}
        if source.board_sha256 is not None:
            expected["board_sha256"] = (source.board_sha256,)
        if self.rule_id != RULE_ID or self.evidence != expected:
            raise ValueError("Unavailable microvia fields must match source evidence")


def unavailable_placed_microvia_diameter_candidate(
    board_path: str, issue: str, board_sha256: str | None
) -> UnavailablePlacedMicroviaDiameterCandidate:
    """Keep missing geometry visible when the authored review cannot run."""
    source = UnavailablePlacedMicroviaDiameterEvidence(board_path, issue, board_sha256)
    evidence = {"board_path": (board_path,), "issue": (issue,)}
    if board_sha256 is not None:
        evidence["board_sha256"] = (board_sha256,)
    return UnavailablePlacedMicroviaDiameterCandidate(
        RULE_ID,
        f"{board_path}#microvia-geometry",
        "Placed microvia diameter review is incomplete.",
        evidence,
        source,
    )
