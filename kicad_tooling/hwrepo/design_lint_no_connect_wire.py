"""Project no-connect wire contacts as source-bound review candidates."""

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_no_connect_wire import NoConnectWireContact, no_connect_wire_contacts
from .source_state_models import SourceHashInventory

RULE_ID = "schematic.no_connect_on_wire"


@dataclass(frozen=True, slots=True)
class NoConnectWireIncomplete:
    root: str
    expected_sha256: str | None
    version: str
    issue: str


def project_no_connect_wire(
    source: NoConnectWireContact | NoConnectWireIncomplete,
) -> CandidateEvidenceProjection:
    if isinstance(source, NoConnectWireIncomplete):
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
            "wire_uuids": source.wire_uuids,
        }
    return CandidateEvidenceProjection(RULE_ID, evidence)


@dataclass(frozen=True, slots=True)
class NoConnectWireCandidate(Candidate):
    source_evidence: NoConnectWireContact | NoConnectWireIncomplete

    @classmethod
    def from_source(
        cls, source: NoConnectWireContact | NoConnectWireIncomplete
    ) -> "NoConnectWireCandidate":
        projection = project_no_connect_wire(source)
        subject = (
            source.root
            if isinstance(source, NoConnectWireIncomplete)
            else (f"{source.instance_path}: {source.marker_uuid}")
        )
        message = (
            "Could not verify no-connect wire contacts. Review the scan issue."
            if isinstance(source, NoConnectWireIncomplete)
            else "A no-connect marker lies on a wire. Review the intended open pin and wire connection."
        )
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_no_connect_wire(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("No-connect candidate must match source evidence")


def no_connect_wire_candidates(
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
            NoConnectWireCandidate.from_source(item) for item in no_connect_wire_contacts(tree)
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            NoConnectWireCandidate.from_source(
                NoConnectWireIncomplete(
                    root_path, hashes.get(root_path), version, f"{type(exc).__name__}: {exc}"
                )
            ),
        )
