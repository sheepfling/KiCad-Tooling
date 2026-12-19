"""Review duplicate parent sheet pin names within one interface."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_hierarchical_labels import (
    HierarchicalBoundary,
    HierarchicalDuplicatePin,
    duplicate_sheet_pin_names,
)

RULE_ID = "schematic.duplicate_sheet_pin_name"


@dataclass(frozen=True, slots=True)
class DuplicateSheetPinCandidate(Candidate):
    source_evidence: HierarchicalDuplicatePin

    @classmethod
    def from_source(cls, source: HierarchicalDuplicatePin) -> "DuplicateSheetPinCandidate":
        projection = project_duplicate_sheet_pin(source)
        return cls(
            projection.rule_id,
            f"{source.boundary.sheet_instance_path}: {source.name}",
            "Multiple parent sheet pins share this exact name. Review the interface.",
            projection.evidence,
            source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_duplicate_sheet_pin(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Duplicate sheet pin candidate must match source evidence")


@dataclass(frozen=True, slots=True)
class DuplicateSheetPinIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


@dataclass(frozen=True, slots=True)
class DuplicateSheetPinIncompleteCandidate(Candidate):
    source_evidence: DuplicateSheetPinIncomplete

    @classmethod
    def from_source(
        cls, source: DuplicateSheetPinIncomplete
    ) -> "DuplicateSheetPinIncompleteCandidate":
        projection = project_incomplete_pin_scan(source)
        return cls(
            projection.rule_id,
            source.root,
            "Could not verify sheet pin names. Review the scan issue.",
            projection.evidence,
            source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_incomplete_pin_scan(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Incomplete sheet pin candidate must match source evidence")


def project_incomplete_pin_scan(source: DuplicateSheetPinIncomplete) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "scan_state": ("incomplete",),
            "schematic": (source.root,),
            "expected_schematic_sha256": (source.expected_sha256 or "<unavailable>",),
            "kicad_version": (source.version,),
            "issue": (source.issue,),
        },
    )


def project_duplicate_sheet_pin(source: HierarchicalDuplicatePin) -> CandidateEvidenceProjection:
    boundary = source.boundary
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "parent": (boundary.parent,),
            "parent_sha256": (boundary.parent_sha256,),
            "child": (boundary.child,),
            "child_sha256": (boundary.child_sha256,),
            "schematic_tree_sha256": (boundary.tree_sha256,),
            "sheet_instance_path": (boundary.sheet_instance_path,),
            "label": (source.name,),
            "parent_pin_uuids": tuple(pin.uuid for pin in source.pins),
        },
    )


def duplicate_sheet_pin_candidates(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[Candidate, ...]:
    return tuple(
        DuplicateSheetPinCandidate.from_source(item)
        for item in duplicate_sheet_pin_names(boundaries)
    )
