"""Bind placed via drill findings to native geometry and project policy."""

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
from .pcb_placed_via_drill import (
    PcbPlacedViaDrillMap,
    undersized_placed_via_drills,
)

RULE_ID: Literal["pcb.placed_via_drill_below_minimum"] = "pcb.placed_via_drill_below_minimum"


@dataclass(frozen=True, slots=True)
class PlacedViaDrillScan:
    """One exact native snapshot and its independently authored limit."""

    source: PcbGeometrySourceEvidence
    requirement: PcbPlacedViaDrillMap
    members: frozenset[PcbViaObservation] = field(init=False)

    def __post_init__(self) -> None:
        if self.source.snapshot.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Placed via evidence requires a reviewed KiCad version")
        if self.source.board_sha256 != self.source.snapshot.board_sha256:
            raise ValueError("Placed via board differs from native evidence")
        object.__setattr__(
            self,
            "members",
            frozenset(undersized_placed_via_drills(self.source.snapshot, self.requirement)),
        )


@dataclass(frozen=True, slots=True)
class PlacedViaDrillEvidence:
    scan: PlacedViaDrillScan
    via: PcbViaObservation

    def __post_init__(self) -> None:
        if self.via not in self.scan.members:
            raise ValueError("Placed via must match source evidence")


def _projection(source: PlacedViaDrillEvidence) -> CandidateEvidenceProjection:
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
            "minimum_drill_nm": (str(scan.requirement.minimum_drill_nm),),
            "via_id": (via.id,),
            "drill_nm": (str(via.drill_nm),),
            "via_kind": (via.kind,),
            "requested_kinds": tuple(scan.requirement.kinds),
        },
    )


def _subject(source: PlacedViaDrillEvidence) -> str:
    return f"{source.scan.source.board_path}#via {source.via.id}"


def _message(source: PlacedViaDrillEvidence) -> str:
    return (
        "A selected placed via has a nominal drill below the project-authored minimum "
        f"({source.scan.requirement.minimum_drill_nm} nm). "
        "Review the via drill and fabrication process."
    )


@dataclass(frozen=True, slots=True)
class PlacedViaDrillCandidate(Candidate):
    source_evidence: PlacedViaDrillEvidence

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )


def placed_via_drill_candidates(
    source: PcbGeometrySourceEvidence, requirement: PcbPlacedViaDrillMap
) -> tuple[PlacedViaDrillCandidate, ...]:
    """Project deterministic findings in stable via identity order."""
    scan = PlacedViaDrillScan(source, requirement)
    result: list[PlacedViaDrillCandidate] = []
    for via in sorted(scan.members, key=lambda item: item.id):
        evidence = PlacedViaDrillEvidence(scan, via)
        projection = _projection(evidence)
        result.append(
            PlacedViaDrillCandidate(
                projection.rule_id,
                _subject(evidence),
                _message(evidence),
                projection.evidence,
                evidence,
            )
        )
    return tuple(result)


def unavailable_placed_via_drill_candidate(
    board_path: str, issue: str, board_sha256: str | None
) -> UnavailablePcbGeometryCandidate:
    """Keep missing geometry visible when the authored review cannot run."""
    return unavailable_pcb_via_candidate(RULE_ID, "drill", board_path, issue, board_sha256, "via")
