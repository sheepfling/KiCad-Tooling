"""Project schematic identity collisions as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_object_identity import SchematicIdentityCollision, schematic_identity_collisions
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.object_uuid_collision"


@dataclass(frozen=True, slots=True)
class SchematicIdentityCollisionIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_schematic_identity_collision(
    source: SchematicIdentityCollision | SchematicIdentityCollisionIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, SchematicIdentityCollisionIncomplete):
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
            "object_uuid": (source.uuid,),
            "object_kinds": source.object_kinds,
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class SchematicIdentityCollisionCandidate(Candidate):
    source_evidence: SchematicIdentityCollision | SchematicIdentityCollisionIncomplete

    @classmethod
    def from_source(
        cls, source: SchematicIdentityCollision | SchematicIdentityCollisionIncomplete
    ) -> "SchematicIdentityCollisionCandidate":
        projection = project_schematic_identity_collision(source)
        subject = (
            source.root
            if isinstance(source, SchematicIdentityCollisionIncomplete)
            else (f"{source.instance_path}: {source.uuid}")
        )
        message = (
            "Could not verify schematic identity collisions. Review the scan issue."
            if isinstance(source, SchematicIdentityCollisionIncomplete)
            else "Multiple source objects share a UUID. Review their identities before relying on source references."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_schematic_identity_collision(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Identity candidate must match source evidence")


def schematic_identity_collision_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for object identity")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(
            SchematicIdentityCollisionCandidate.from_source(item)
            for item in schematic_identity_collisions(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            SchematicIdentityCollisionCandidate.from_source(
                SchematicIdentityCollisionIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
