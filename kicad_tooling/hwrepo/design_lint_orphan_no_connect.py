"""Project orphan no-connect markers as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_orphan_no_connects import OrphanNoConnect, orphan_no_connects
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.orphan_no_connect"


@dataclass(frozen=True, slots=True)
class OrphanNoConnectIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_orphan_no_connect(
    source: OrphanNoConnect | OrphanNoConnectIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, OrphanNoConnectIncomplete):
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
            "marker_uuid": (source.uuid,),
            "marker_mm": tuple(str(value) for value in source.point),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class OrphanNoConnectCandidate(Candidate):
    source_evidence: OrphanNoConnect | OrphanNoConnectIncomplete

    @classmethod
    def from_source(
        cls, source: OrphanNoConnect | OrphanNoConnectIncomplete
    ) -> "OrphanNoConnectCandidate":
        projection = project_orphan_no_connect(source)
        subject = (
            source.root
            if isinstance(source, OrphanNoConnectIncomplete)
            else (f"{source.instance_path}: {source.uuid}")
        )
        message = (
            "Could not verify orphan no-connect markers. Review the scan issue."
            if isinstance(source, OrphanNoConnectIncomplete)
            else "A no-connect marker has no source pin, wire, bus or label contact. Review its intended pin."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_orphan_no_connect(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("No-connect candidate must match source evidence")


def orphan_no_connect_candidates(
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
            OrphanNoConnectCandidate.from_source(item) for item in orphan_no_connects(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            OrphanNoConnectCandidate.from_source(
                OrphanNoConnectIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
