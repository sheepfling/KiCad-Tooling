"""Project label anchor collisions as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_label_anchor_collisions import LabelAnchorCollision, label_anchor_collisions
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.label_anchor_name_collision"


@dataclass(frozen=True, slots=True)
class LabelAnchorCollisionIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_label_anchor_collision(
    source: LabelAnchorCollision | LabelAnchorCollisionIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, LabelAnchorCollisionIncomplete):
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
            "anchor_mm": tuple(str(value) for value in source.point),
            "label_uuids": tuple(label.uuid for label in source.labels),
            "label_text": tuple(label.text for label in source.labels),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class LabelAnchorCollisionCandidate(Candidate):
    source_evidence: LabelAnchorCollision | LabelAnchorCollisionIncomplete

    @classmethod
    def from_source(
        cls, source: LabelAnchorCollision | LabelAnchorCollisionIncomplete
    ) -> "LabelAnchorCollisionCandidate":
        projection = project_label_anchor_collision(source)
        subject = (
            source.root
            if isinstance(source, LabelAnchorCollisionIncomplete)
            else (source.instance_path + ": " + ", ".join(label.text for label in source.labels))
        )
        message = (
            "Could not verify label anchor collisions. Review the scan issue."
            if isinstance(source, LabelAnchorCollisionIncomplete)
            else "Different label names share an anchor. Review the intended net naming and connection."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_label_anchor_collision(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Label collision candidate must match source evidence")


def label_anchor_collision_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for label anchor geometry")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(
            LabelAnchorCollisionCandidate.from_source(item)
            for item in label_anchor_collisions(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            LabelAnchorCollisionCandidate.from_source(
                LabelAnchorCollisionIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
