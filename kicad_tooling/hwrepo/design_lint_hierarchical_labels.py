"""Source-bound hierarchical interface review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_hierarchical_labels import (
    HierarchicalBoundary,
    HierarchicalLabelMismatch,
    hierarchical_label_mismatches,
    label_mismatches_from_boundaries,
)
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.hierarchical_label_mismatch"


@dataclass(frozen=True, slots=True)
class HierarchicalLabelScanIncomplete:
    root: str
    expected_sha256: str | None
    netlist_sha256: str | None
    version: str
    issue: str


def project_hierarchical_label(
    source: HierarchicalLabelMismatch | HierarchicalLabelScanIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, HierarchicalLabelScanIncomplete):
        evidence = {
            "scan_state": ("incomplete",),
            "schematic": (source.root,),
            "expected_schematic_sha256": (source.expected_sha256 or "<unavailable>",),
            "netlist_sha256": (source.netlist_sha256 or "<unavailable>",),
            "kicad_version": (source.version,),
            "issue": (source.issue,),
        }
    else:
        evidence = {
            "scan_state": ("complete",),
            "parent": (source.parent,),
            "parent_sha256": (source.parent_sha256,),
            "child": (source.child,),
            "child_sha256": (source.child_sha256,),
            "schematic_tree_sha256": (source.tree_sha256,),
            "sheet_instance_path": (source.sheet_instance_path,),
            "sheet_uuid": (source.sheet_uuid,),
            "parent_only": source.parent_only,
            "child_only": source.child_only,
            "parent_pin_uuids": tuple(anchor.uuid for anchor in source.parent_anchors),
            "child_label_uuids": tuple(anchor.uuid for anchor in source.child_anchors),
        }
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class HierarchicalLabelCandidate(Candidate):
    source_evidence: HierarchicalLabelMismatch | HierarchicalLabelScanIncomplete

    @classmethod
    def from_source(
        cls, source: HierarchicalLabelMismatch | HierarchicalLabelScanIncomplete
    ) -> "HierarchicalLabelCandidate":
        projection = project_hierarchical_label(source)
        subject = (
            source.root
            if isinstance(source, HierarchicalLabelScanIncomplete)
            else source.sheet_instance_path
        )
        message = (
            "Could not verify hierarchical label scope. Review the scan issue."
            if isinstance(source, HierarchicalLabelScanIncomplete)
            else "Parent sheet pins and child hierarchical labels differ. Review the interface."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_hierarchical_label(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Hierarchical label candidate must match source evidence")


def hierarchical_label_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    hashes: SourceHashInventory,
    netlist_sha256: str | None,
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
            raise ValueError("Unsupported exact KiCad version for hierarchical label review")
        findings = (
            label_mismatches_from_boundaries(boundaries)
            if boundaries is not None
            else hierarchical_label_mismatches(root, root_path, project_directory, hashes)
        )
        return tuple(HierarchicalLabelCandidate.from_source(source) for source in findings)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            HierarchicalLabelCandidate.from_source(
                HierarchicalLabelScanIncomplete(
                    root_path,
                    hashes.get(root_path),
                    netlist_sha256,
                    version,
                    f"{type(exc).__name__}: {exc}",
                )
            ),
        )
