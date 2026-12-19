"""Project label wire near misses as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_label_interior import LabelWireInterior, label_wire_interiors
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.label_on_wire_interior"


@dataclass(frozen=True, slots=True)
class LabelInteriorIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_label_interior(
    source: LabelWireInterior | LabelInteriorIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, LabelInteriorIncomplete):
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
            "label": (source.label.text,),
            "label_kind": (source.label.kind,),
            "wire_uuid": (source.wire_uuid,),
            "label_mm": tuple(str(value) for value in source.label.point),
            "wire_start_mm": tuple(str(value) for value in source.start),
            "wire_end_mm": tuple(str(value) for value in source.end),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class LabelInteriorCandidate(Candidate):
    source_evidence: LabelWireInterior | LabelInteriorIncomplete

    @classmethod
    def from_source(
        cls, source: LabelWireInterior | LabelInteriorIncomplete
    ) -> "LabelInteriorCandidate":
        projection = project_label_interior(source)
        subject = (
            source.root
            if isinstance(source, LabelInteriorIncomplete)
            else (f"{source.instance_path}: {source.label.text}")
        )
        message = (
            "Could not verify label wire interiors. Review the scan issue."
            if isinstance(source, LabelInteriorIncomplete)
            else "A label overlaps a wire interior without an explicit wire endpoint. Review connectivity."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_label_interior(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Label geometry candidate must match source evidence")


def label_interior_candidates(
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
        return tuple(
            LabelInteriorCandidate.from_source(item) for item in label_wire_interiors(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            LabelInteriorCandidate.from_source(
                LabelInteriorIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
