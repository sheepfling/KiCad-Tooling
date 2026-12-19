"""Project collinear wire overlaps as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_wire_overlaps import WireInteriorOverlap, wire_overlap_findings
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.collinear_wire_overlap"


@dataclass(frozen=True, slots=True)
class WireOverlapIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_wire_overlap(
    source: WireInteriorOverlap | WireOverlapIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, WireOverlapIncomplete):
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
            "wire_uuids": (source.first_uuid, source.second_uuid),
            "overlap_start_mm": tuple(str(value) for value in source.start),
            "overlap_end_mm": tuple(str(value) for value in source.end),
            "overlap_length_mm": (str(source.length_mm),),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class WireOverlapCandidate(Candidate):
    source_evidence: WireInteriorOverlap | WireOverlapIncomplete

    @classmethod
    def from_source(
        cls, source: WireInteriorOverlap | WireOverlapIncomplete
    ) -> "WireOverlapCandidate":
        projection = project_wire_overlap(source)
        subject = (
            source.root
            if isinstance(source, WireOverlapIncomplete)
            else (f"{source.instance_path}: {source.first_uuid}, {source.second_uuid}")
        )
        message = (
            "Could not verify overlapping wires. Review the scan issue."
            if isinstance(source, WireOverlapIncomplete)
            else "Distinct collinear wires overlap. Review the intended drawing and connectivity."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_wire_overlap(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Wire overlap candidate must match source evidence")


def wire_overlap_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for wire overlap")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(WireOverlapCandidate.from_source(item) for item in wire_overlap_findings(tree))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            WireOverlapCandidate.from_source(
                WireOverlapIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
