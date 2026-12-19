"""Project conflicting child hierarchical label declarations for review."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_hierarchical_labels import (
    HierarchicalBoundary,
    HierarchicalConflictingLabels,
    conflicting_hierarchical_labels,
)

RULE_ID = "schematic.conflicting_hierarchical_label_shapes"


@dataclass(frozen=True, slots=True)
class HierarchicalConflictIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_hierarchical_conflict(
    source: HierarchicalConflictingLabels | HierarchicalConflictIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, HierarchicalConflictIncomplete):
        evidence = {
            "scan_state": ("incomplete",),
            "schematic": (source.root,),
            "expected_schematic_sha256": (source.expected_sha256 or "<unavailable>",),
            "kicad_version": (source.version,),
            "issue": (source.issue,),
        }
    else:
        evidence = {
            "scan_state": ("complete",),
            "child": (source.boundary.child,),
            "child_sha256": (source.boundary.child_sha256,),
            "schematic_tree_sha256": (source.boundary.tree_sha256,),
            "sheet_instance_path": (source.boundary.sheet_instance_path,),
            "label": (source.name,),
            "label_uuids": tuple(item.uuid for item in source.labels),
            "label_shapes": tuple(item.shape for item in source.labels),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class HierarchicalConflictCandidate(Candidate):
    source_evidence: HierarchicalConflictingLabels | HierarchicalConflictIncomplete

    @classmethod
    def from_source(
        cls, source: HierarchicalConflictingLabels | HierarchicalConflictIncomplete
    ) -> "HierarchicalConflictCandidate":
        projection = project_hierarchical_conflict(source)
        subject = (
            source.root
            if isinstance(source, HierarchicalConflictIncomplete)
            else (f"{source.boundary.sheet_instance_path}: {source.name}")
        )
        message = (
            "Could not verify hierarchical label declarations. Review the scan issue."
            if isinstance(source, HierarchicalConflictIncomplete)
            else "Repeated child labels declare different shapes. Review the interface."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_hierarchical_conflict(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Hierarchical conflict candidate must match source evidence")


def hierarchical_conflict_candidates(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[Candidate, ...]:
    return tuple(
        HierarchicalConflictCandidate.from_source(item)
        for item in conflicting_hierarchical_labels(boundaries)
    )
