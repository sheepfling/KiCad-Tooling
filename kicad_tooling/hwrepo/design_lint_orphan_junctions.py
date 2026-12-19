"""Project orphan junctions as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_orphan_junctions import OrphanJunction, orphan_junctions
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.orphan_junction"


@dataclass(frozen=True, slots=True)
class OrphanJunctionIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_orphan_junction(
    source: OrphanJunction | OrphanJunctionIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, OrphanJunctionIncomplete):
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
            "junction_uuid": (source.uuid,),
            "junction_mm": tuple(str(value) for value in source.point),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class OrphanJunctionCandidate(Candidate):
    source_evidence: OrphanJunction | OrphanJunctionIncomplete

    @classmethod
    def from_source(
        cls, source: OrphanJunction | OrphanJunctionIncomplete
    ) -> "OrphanJunctionCandidate":
        projection = project_orphan_junction(source)
        subject = (
            source.root
            if isinstance(source, OrphanJunctionIncomplete)
            else (f"{source.instance_path}: {source.uuid}")
        )
        message = (
            "Could not verify orphan junctions. Review the scan issue."
            if isinstance(source, OrphanJunctionIncomplete)
            else "A junction has no incident wire. Review whether the marker or a connection is missing."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_orphan_junction(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Junction candidate must match source evidence")


def orphan_junction_candidates(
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
        return tuple(OrphanJunctionCandidate.from_source(item) for item in orphan_junctions(tree))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            OrphanJunctionCandidate.from_source(
                OrphanJunctionIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
