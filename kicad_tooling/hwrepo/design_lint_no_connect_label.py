"""Project no-connect label contacts as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_no_connect_label import NoConnectLabelContact, no_connect_label_contacts
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.no_connect_on_label"


@dataclass(frozen=True, slots=True)
class NoConnectLabelIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_no_connect_label(
    source: NoConnectLabelContact | NoConnectLabelIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, NoConnectLabelIncomplete):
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
            "marker_uuid": (source.marker_uuid,),
            "marker_mm": tuple(str(value) for value in source.marker),
            "label_uuids": tuple(label.uuid for label in source.labels),
            "label_text": tuple(label.text for label in source.labels),
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class NoConnectLabelCandidate(Candidate):
    source_evidence: NoConnectLabelContact | NoConnectLabelIncomplete

    @classmethod
    def from_source(
        cls, source: NoConnectLabelContact | NoConnectLabelIncomplete
    ) -> "NoConnectLabelCandidate":
        projection = project_no_connect_label(source)
        subject = (
            source.root
            if isinstance(source, NoConnectLabelIncomplete)
            else (f"{source.instance_path}: {source.marker_uuid}")
        )
        message = (
            "Could not verify no-connect label contacts. Review the scan issue."
            if isinstance(source, NoConnectLabelIncomplete)
            else "A no-connect marker coincides with a label. Review the intended pin and label connection."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_no_connect_label(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("No-connect candidate must match source evidence")


def no_connect_label_candidates(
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
            NoConnectLabelCandidate.from_source(item) for item in no_connect_label_contacts(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            NoConnectLabelCandidate.from_source(
                NoConnectLabelIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
