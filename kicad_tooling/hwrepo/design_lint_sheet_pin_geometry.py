"""Project sheet-pin wire near misses as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_hierarchical_labels import HierarchicalBoundary
from .schematic_sheet_pin_geometry import SheetPinWireNearMiss, sheet_pin_wire_near_misses
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.sheet_pin_near_wire_endpoint"


@dataclass(frozen=True, slots=True)
class SheetPinGeometryIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_sheet_pin_geometry(
    source: SheetPinWireNearMiss | SheetPinGeometryIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, SheetPinGeometryIncomplete):
        evidence = {
            "scan_state": ("incomplete",),
            "schematic": (source.root,),
            "expected_schematic_sha256": (source.expected_sha256 or "<unavailable>",),
            "kicad_version": (source.version,),
            "issue": (source.issue,),
        }
    else:
        boundary = source.boundary.interface
        evidence = {
            "scan_state": ("complete",),
            "parent": (boundary.parent,),
            "parent_sha256": (boundary.parent_sha256,),
            "schematic_tree_sha256": (boundary.tree_sha256,),
            "sheet_instance_path": (boundary.sheet_instance_path,),
            "sheet_pin_uuid": (source.pin.uuid,),
            "sheet_pin_name": (source.pin.name,),
            "wire_uuid": (source.wire_uuid,),
            "pin_mm": tuple(str(value) for value in source.pin.point),
            "endpoint_mm": tuple(str(value) for value in source.endpoint),
            "distance_mm": (str(source.distance_mm),),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class SheetPinGeometryCandidate(Candidate):
    source_evidence: SheetPinWireNearMiss | SheetPinGeometryIncomplete

    @classmethod
    def from_source(
        cls, source: SheetPinWireNearMiss | SheetPinGeometryIncomplete
    ) -> "SheetPinGeometryCandidate":
        projection = project_sheet_pin_geometry(source)
        subject = (
            source.root
            if isinstance(source, SheetPinGeometryIncomplete)
            else (f"{source.boundary.interface.sheet_instance_path}: {source.pin.name}")
        )
        message = (
            "Could not verify sheet pin wire geometry. Review the scan issue."
            if isinstance(source, SheetPinGeometryIncomplete)
            else "A sheet pin narrowly misses a wire endpoint. Review the intended connection."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_sheet_pin_geometry(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Sheet pin geometry candidate must match source evidence")


def sheet_pin_geometry_candidates(
    root: Path,
    root_path: str,
    directory: str,
    hashes: SourceHashInventory,
    version: str,
    boundaries: tuple[HierarchicalBoundary, ...] | None,
    issue: str | None,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for sheet pin geometry")
        if boundaries is None:
            raise ValueError(issue or "Hierarchy capture unavailable")
        return tuple(
            SheetPinGeometryCandidate.from_source(item)
            for item in sheet_pin_wire_near_misses(
                root, root_path, directory, hashes, boundaries, tree
            )
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            SheetPinGeometryCandidate.from_source(
                SheetPinGeometryIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
