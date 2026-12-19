"""Project orphan labels as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_orphan_labels import OrphanLabel, orphan_labels
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.orphan_label"


@dataclass(frozen=True, slots=True)
class OrphanLabelIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_orphan_label(
    source: OrphanLabel | OrphanLabelIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, OrphanLabelIncomplete):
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
            "schematic": (source.source,),
            "schematic_sha256": (source.source_sha256,),
            "schematic_tree_sha256": (source.tree_sha256,),
            "sheet_instance_path": (source.instance_path,),
            "label_uuid": (source.label.uuid,),
            "label_kind": (source.label.kind,),
            "label_text": (source.label.text,),
            "label_mm": tuple(str(value) for value in source.label.point),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class OrphanLabelCandidate(Candidate):
    source_evidence: OrphanLabel | OrphanLabelIncomplete

    @classmethod
    def from_source(cls, source: OrphanLabel | OrphanLabelIncomplete) -> "OrphanLabelCandidate":
        projection = project_orphan_label(source)
        subject = (
            source.root
            if isinstance(source, OrphanLabelIncomplete)
            else (f"{source.instance_path}: {source.label.uuid}")
        )
        message = (
            "Could not verify orphan labels. Review the scan issue."
            if isinstance(source, OrphanLabelIncomplete)
            else "A label has no source contact. Review its intended connection."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_orphan_label(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Label candidate must match source evidence")


def orphan_label_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for label geometry")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(OrphanLabelCandidate.from_source(item) for item in orphan_labels(tree))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            OrphanLabelCandidate.from_source(
                OrphanLabelIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
