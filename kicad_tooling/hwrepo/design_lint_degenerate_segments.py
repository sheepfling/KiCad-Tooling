"""Project degenerate segments as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_degenerate_segments import DegenerateSegment, degenerate_segments
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.degenerate_segment"


@dataclass(frozen=True, slots=True)
class DegenerateSegmentIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_degenerate_segment(
    source: DegenerateSegment | DegenerateSegmentIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, DegenerateSegmentIncomplete):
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
            "segment_uuid": (source.uuid,),
            "segment_kind": (source.kind,),
            "start_mm": tuple(str(value) for value in source.start),
            "end_mm": tuple(str(value) for value in source.end),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class DegenerateSegmentCandidate(Candidate):
    source_evidence: DegenerateSegment | DegenerateSegmentIncomplete

    @classmethod
    def from_source(
        cls, source: DegenerateSegment | DegenerateSegmentIncomplete
    ) -> "DegenerateSegmentCandidate":
        projection = project_degenerate_segment(source)
        subject = (
            source.root
            if isinstance(source, DegenerateSegmentIncomplete)
            else (f"{source.instance_path}: {source.uuid}")
        )
        message = (
            "Could not verify degenerate segments. Review the scan issue."
            if isinstance(source, DegenerateSegmentIncomplete)
            else "A wire or bus segment has coincident endpoints. Review the source object."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_degenerate_segment(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Segment candidate must match source evidence")


def degenerate_segment_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for junction geometry")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(
            DegenerateSegmentCandidate.from_source(item) for item in degenerate_segments(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            DegenerateSegmentCandidate.from_source(
                DegenerateSegmentIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
