"""Project duplicate no-connect markers as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_duplicate_no_connects import DuplicateNoConnect, duplicate_no_connects
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.duplicate_no_connect"


@dataclass(frozen=True, slots=True)
class DuplicateNoConnectIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_duplicate_no_connect(
    source: DuplicateNoConnect | DuplicateNoConnectIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, DuplicateNoConnectIncomplete):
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
class DuplicateNoConnectCandidate(Candidate):
    source_evidence: DuplicateNoConnect | DuplicateNoConnectIncomplete

    @classmethod
    def from_source(
        cls, source: DuplicateNoConnect | DuplicateNoConnectIncomplete
    ) -> "DuplicateNoConnectCandidate":
        projection = project_duplicate_no_connect(source)
        marker_ids = ", ".join(source.uuids) if isinstance(source, DuplicateNoConnect) else ""
        subject = (
            source.root
            if isinstance(source, DuplicateNoConnectIncomplete)
            else f"{source.instance_path}: {marker_ids}"
        )
        message = (
            "Could not verify duplicate no-connect markers. Review the scan issue."
            if isinstance(source, DuplicateNoConnectIncomplete)
            else "Multiple no-connect markers share a position. Review the intended open pin."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_duplicate_no_connect(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("No-connect candidate must match source evidence")


def duplicate_no_connect_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for no-connect geometry")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(
            DuplicateNoConnectCandidate.from_source(item) for item in duplicate_no_connects(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            DuplicateNoConnectCandidate.from_source(
                DuplicateNoConnectIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
