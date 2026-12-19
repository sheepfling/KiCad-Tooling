"""Bind placed microvia annular findings to native geometry and project policy."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_pcb_unavailable_geometry import (
    UnavailablePcbGeometryCandidate,
    unavailable_microvia_candidate,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_placed_microvia_annular import (
    PcbPlacedMicroviaAnnularMap,
    undersized_placed_microvia_annuli,
)

RULE_ID: Literal["pcb.placed_microvia_annular_below_minimum"] = (
    "pcb.placed_microvia_annular_below_minimum"
)


@dataclass(frozen=True, slots=True)
class PlacedMicroviaAnnularScan:
    """One exact native snapshot and its independently authored limit."""

    source: PcbGeometrySourceEvidence
    requirement: PcbPlacedMicroviaAnnularMap
    members: frozenset[PcbViaObservation] = field(init=False)

    def __post_init__(self) -> None:
        if self.source.snapshot.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Placed microvia evidence requires a reviewed KiCad version")
        if self.source.board_sha256 != self.source.snapshot.board_sha256:
            raise ValueError("Placed microvia board differs from native evidence")
        object.__setattr__(
            self,
            "members",
            frozenset(undersized_placed_microvia_annuli(self.source.snapshot, self.requirement)),
        )


@dataclass(frozen=True, slots=True)
class PlacedMicroviaAnnularEvidence:
    scan: PlacedMicroviaAnnularScan
    via: PcbViaObservation

    def __post_init__(self) -> None:
        if self.via not in self.scan.members:
            raise ValueError("Placed microvia must match source evidence")


def _projection(source: PlacedMicroviaAnnularEvidence) -> CandidateEvidenceProjection:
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
            "minimum_annular_width_nm": (str(scan.requirement.minimum_annular_width_nm),),
            "via_id": (via.id,),
            "drill_nm": (str(via.drill_nm),),
            "via_layer_widths_nm": tuple(f"{w.layer}:{w.diameter_nm}" for w in via.layer_widths),
        },
    )


def _subject(source: PlacedMicroviaAnnularEvidence) -> str:
    return f"{source.scan.source.board_path}#microvia {source.via.id}"


def _message(source: PlacedMicroviaAnnularEvidence) -> str:
    return (
        "A placed microvia has a nominal annular width below the project-authored minimum "
        f"({source.scan.requirement.minimum_annular_width_nm} nm) on at least one layer. "
        "Review the via annulus and fabrication process."
    )


@dataclass(frozen=True, slots=True)
class PlacedMicroviaAnnularCandidate(Candidate):
    source_evidence: PlacedMicroviaAnnularEvidence

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )


def placed_microvia_annular_candidates(
    source: PcbGeometrySourceEvidence, requirement: PcbPlacedMicroviaAnnularMap
) -> tuple[PlacedMicroviaAnnularCandidate, ...]:
    """Project deterministic findings in stable via identity order."""
    scan = PlacedMicroviaAnnularScan(source, requirement)
    result: list[PlacedMicroviaAnnularCandidate] = []
    for via in sorted(scan.members, key=lambda item: item.id):
        evidence = PlacedMicroviaAnnularEvidence(scan, via)
        projection = _projection(evidence)
        result.append(
            PlacedMicroviaAnnularCandidate(
                projection.rule_id,
                _subject(evidence),
                _message(evidence),
                projection.evidence,
                evidence,
            )
        )
    return tuple(result)


def unavailable_placed_microvia_annular_candidate(
    board_path: str, issue: str, board_sha256: str | None
) -> UnavailablePcbGeometryCandidate:
    """Keep missing geometry visible when the authored review cannot run."""
    return unavailable_microvia_candidate(RULE_ID, "annular", board_path, issue, board_sha256)
