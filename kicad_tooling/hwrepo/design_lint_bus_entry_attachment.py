"""Project collinear bus entry attachments as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_bus_entry_geometry import BusEntryAttachment, unattached_bus_entries
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.bus_entry_attachment_missing"


@dataclass(frozen=True, slots=True)
class BusEntryAttachmentIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_bus_entry_attachment(
    source: BusEntryAttachment | BusEntryAttachmentIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, BusEntryAttachmentIncomplete):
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
            "entry_uuid": (source.entry_uuid,),
            "bus_contact": (str(source.bus_contact),),
            "wire_endpoint_contact": (str(source.wire_contact),),
            "entry_start_mm": tuple(str(value) for value in source.start),
            "entry_end_mm": tuple(str(value) for value in source.end),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class BusEntryAttachmentCandidate(Candidate):
    source_evidence: BusEntryAttachment | BusEntryAttachmentIncomplete

    @classmethod
    def from_source(
        cls, source: BusEntryAttachment | BusEntryAttachmentIncomplete
    ) -> "BusEntryAttachmentCandidate":
        projection = project_bus_entry_attachment(source)
        subject = (
            source.root
            if isinstance(source, BusEntryAttachmentIncomplete)
            else (f"{source.instance_path}: {source.entry_uuid}")
        )
        message = (
            "Could not verify bus entry attachment. Review the scan issue."
            if isinstance(source, BusEntryAttachmentIncomplete)
            else "A bus entry lacks a matching bus and wire endpoint attachment. Review the drawing."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_bus_entry_attachment(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Bus entry candidate must match source evidence")


def bus_entry_attachment_candidates(
    root: Path,
    root_path: str,
    hashes: SourceHashInventory,
    version: str,
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[Candidate, ...]:
    try:
        if version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Unsupported exact KiCad version for bus entry attachment")
        if tree is None:
            raise ValueError("Hierarchy capture unavailable")
        return tuple(
            BusEntryAttachmentCandidate.from_source(item) for item in unattached_bus_entries(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            BusEntryAttachmentCandidate.from_source(
                BusEntryAttachmentIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
