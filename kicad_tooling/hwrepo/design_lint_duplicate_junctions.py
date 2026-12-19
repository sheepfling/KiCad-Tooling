"""Project duplicate junction markers as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_duplicate_junctions import DuplicateJunction, duplicate_junctions
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.duplicate_junction"


@dataclass(frozen=True, slots=True)
class DuplicateJunctionIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_duplicate_junction(
    source: DuplicateJunction | DuplicateJunctionIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, DuplicateJunctionIncomplete):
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
            "marker_uuids": source.uuids,
            "marker_mm": tuple(str(value) for value in source.point),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class DuplicateJunctionCandidate(Candidate):
    source_evidence: DuplicateJunction | DuplicateJunctionIncomplete

    @classmethod
    def from_source(
        cls, source: DuplicateJunction | DuplicateJunctionIncomplete
    ) -> "DuplicateJunctionCandidate":
        projection = project_duplicate_junction(source)
        marker_ids = ", ".join(source.uuids) if isinstance(source, DuplicateJunction) else ""
        subject = (
            source.root
            if isinstance(source, DuplicateJunctionIncomplete)
            else f"{source.instance_path}: {marker_ids}"
        )
        message = (
            "Could not verify duplicate junction markers. Review the scan issue."
            if isinstance(source, DuplicateJunctionIncomplete)
            else "Multiple junction markers share a position. Review the intended wire junction."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_duplicate_junction(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Junction candidate must match source evidence")


def duplicate_junction_candidates(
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
            DuplicateJunctionCandidate.from_source(item) for item in duplicate_junctions(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            DuplicateJunctionCandidate.from_source(
                DuplicateJunctionIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
