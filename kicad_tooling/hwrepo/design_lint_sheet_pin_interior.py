"""Project sheet-pin wire near misses as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_hierarchical_labels import HierarchicalBoundary
from .schematic_sheet_pin_interior import SheetPinWireInterior, sheet_pin_wire_interiors
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.sheet_pin_on_wire_interior"


@dataclass(frozen=True, slots=True)
class SheetPinInteriorIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_sheet_pin_interior(
    source: SheetPinWireInterior | SheetPinInteriorIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, SheetPinInteriorIncomplete):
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
            "wire_start_mm": tuple(str(value) for value in source.start),
            "wire_end_mm": tuple(str(value) for value in source.end),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class SheetPinInteriorCandidate(Candidate):
    source_evidence: SheetPinWireInterior | SheetPinInteriorIncomplete

    @classmethod
    def from_source(
        cls, source: SheetPinWireInterior | SheetPinInteriorIncomplete
    ) -> "SheetPinInteriorCandidate":
        projection = project_sheet_pin_interior(source)
        subject = (
            source.root
            if isinstance(source, SheetPinInteriorIncomplete)
            else (f"{source.boundary.interface.sheet_instance_path}: {source.pin.name}")
        )
        message = (
            "Could not verify sheet pin wire interiors. Review the scan issue."
            if isinstance(source, SheetPinInteriorIncomplete)
            else "A sheet pin overlaps a wire interior without a nearby endpoint or junction. Review connectivity."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_sheet_pin_interior(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Sheet pin geometry candidate must match source evidence")


def sheet_pin_interior_candidates(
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
        if boundaries is None or tree is None:
            raise ValueError(issue or "Hierarchy capture unavailable")
        return tuple(
            SheetPinInteriorCandidate.from_source(item)
            for item in sheet_pin_wire_interiors(tree, boundaries)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            SheetPinInteriorCandidate.from_source(
                SheetPinInteriorIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
