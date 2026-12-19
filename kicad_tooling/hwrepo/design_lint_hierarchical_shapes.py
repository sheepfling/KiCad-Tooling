"""Review differing source-declared shapes at hierarchical interfaces."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_hierarchical_labels import (
    HierarchicalBoundary,
    HierarchicalShapeMismatch,
    hierarchical_shape_mismatches,
    shape_mismatches_from_boundaries,
)
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.hierarchical_label_shape_mismatch"


@dataclass(frozen=True, slots=True)
class HierarchicalShapeIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_shape(
    source: HierarchicalShapeMismatch | HierarchicalShapeIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, HierarchicalShapeIncomplete):
        evidence = {
            "scan_state": ("incomplete",),
            "schematic": (source.root,),
            "expected_schematic_sha256": (source.expected_sha256 or "<unavailable>",),
            "kicad_version": (source.version,),
            "issue": (source.issue,),
        }
    else:
        boundary = source.boundary
        evidence = {
            "scan_state": ("complete",),
            "parent": (boundary.parent,),
            "parent_sha256": (boundary.parent_sha256,),
            "child": (boundary.child,),
            "child_sha256": (boundary.child_sha256,),
            "schematic_tree_sha256": (boundary.tree_sha256,),
            "sheet_instance_path": (boundary.sheet_instance_path,),
            "label": (source.name,),
            "parent_pin_uuids": tuple(item.uuid for item in source.parent),
            "parent_shapes": tuple(item.shape for item in source.parent),
            "child_label_uuids": tuple(item.uuid for item in source.child),
            "child_shapes": tuple(item.shape for item in source.child),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class HierarchicalShapeCandidate(Candidate):
    source_evidence: HierarchicalShapeMismatch | HierarchicalShapeIncomplete

    @classmethod
    def from_source(
        cls, source: HierarchicalShapeMismatch | HierarchicalShapeIncomplete
    ) -> "HierarchicalShapeCandidate":
        projection = project_shape(source)
        subject = (
            source.root
            if isinstance(source, HierarchicalShapeIncomplete)
            else f"{source.boundary.sheet_instance_path}: {source.name}"
        )
        message = (
            "Could not verify hierarchical interface shapes. Review the scan issue."
            if isinstance(source, HierarchicalShapeIncomplete)
            else "Parent pin and child label declare different shapes. Review the interface direction."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_shape(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Hierarchical shape candidate must match source evidence")


def hierarchical_shape_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    hashes: SourceHashInventory,
    version: str,
    rules: tuple[DesignLintRuleOverride, ...],
    boundaries: tuple[HierarchicalBoundary, ...] | None = None,
    scan_issue: str | None = None,
) -> tuple[Candidate, ...]:
    override = next((item for item in rules if item.rule_id == RULE_ID), None)
    if override is None or override.mode == "off":
        return ()
    try:
        if scan_issue is not None:
            raise ValueError(scan_issue)
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for hierarchical shape review")
        findings = (
            shape_mismatches_from_boundaries(boundaries)
            if boundaries is not None
            else hierarchical_shape_mismatches(root, root_path, project_directory, hashes)
        )
        return tuple(HierarchicalShapeCandidate.from_source(source) for source in findings)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            HierarchicalShapeCandidate.from_source(
                HierarchicalShapeIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
