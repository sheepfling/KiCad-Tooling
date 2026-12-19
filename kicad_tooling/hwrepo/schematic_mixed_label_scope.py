"""Review same-sheet local and global labels with identical text."""

import hashlib
from collections import defaultdict
from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_geometry_source import schematic_root, schematic_scalar
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION
from .schematic_wire_geometry import label_anchors


@dataclass(frozen=True, slots=True)
class MixedLabelScopeEvidence:
    schematic: str
    schematic_sha256: str
    tree_sha256: str
    sheet_instance_path: str
    netlist_sha256: str | None
    kicad_version: str
    label: str
    local_uuids: tuple[str, ...]
    global_uuids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.label or not self.local_uuids or not self.global_uuids:
            raise ValueError("Mixed label scope requires both local and global labels")
        if set(self.local_uuids) & set(self.global_uuids):
            raise ValueError("Local and global labels must have distinct source UUIDs")


@dataclass(frozen=True, slots=True)
class MixedLabelScopeIncompleteEvidence:
    schematic: str
    expected_schematic_sha256: str | None
    netlist_sha256: str | None
    kicad_version: str
    issue: str


def project_mixed_label_scope(
    source: MixedLabelScopeEvidence | MixedLabelScopeIncompleteEvidence,
) -> CandidateEvidenceProjection:
    if isinstance(source, MixedLabelScopeIncompleteEvidence):
        return CandidateEvidenceProjection(
            rule_id="schematic.mixed_label_scope",
            evidence={
                "scan_state": ("incomplete",),
                "schematic": (source.schematic,),
                "expected_schematic_sha256": (source.expected_schematic_sha256 or "<unavailable>",),
                "netlist_sha256": (source.netlist_sha256 or "<unavailable>",),
                "kicad_version": (source.kicad_version,),
                "issue": (source.issue,),
            },
        )
    return CandidateEvidenceProjection(
        rule_id="schematic.mixed_label_scope",
        evidence={
            "scan_state": ("complete",),
            "schematic": (source.schematic,),
            "schematic_sha256": (source.schematic_sha256,),
            "schematic_tree_sha256": (source.tree_sha256,),
            "sheet_instance_path": (source.sheet_instance_path,),
            "netlist_sha256": (source.netlist_sha256 or "<unavailable>",),
            "kicad_version": (source.kicad_version,),
            "label": (source.label,),
            "local_label_uuids": source.local_uuids,
            "global_label_uuids": source.global_uuids,
        },
    )


@dataclass(frozen=True, slots=True)
class MixedLabelScopeCandidate(Candidate):
    source_evidence: MixedLabelScopeEvidence | MixedLabelScopeIncompleteEvidence

    @classmethod
    def from_source_evidence(
        cls, source: MixedLabelScopeEvidence | MixedLabelScopeIncompleteEvidence
    ) -> "MixedLabelScopeCandidate":
        projection = project_mixed_label_scope(source)
        if isinstance(source, MixedLabelScopeIncompleteEvidence):
            return cls(
                rule_id=projection.rule_id,
                subject=f"{source.schematic}: mixed label scope scan",
                message="Could not verify mixed label scope. Review the scan issue.",
                evidence=projection.evidence,
                source_evidence=source,
            )
        return cls(
            rule_id=projection.rule_id,
            subject=f"{source.sheet_instance_path}: mixed label scope {source.label}",
            message=(
                "Local and global labels share a spelling on this sheet. Review whether "
                "the local label is intended to connect to the global net."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mixed_label_scope(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Mixed label scope candidate must match source evidence")


def mixed_label_scope_evidence(
    source: bytes,
    *,
    schematic: str,
    schematic_sha256: str,
    tree_sha256: str,
    sheet_instance_path: str,
    netlist_sha256: str | None,
    kicad_version: str,
) -> tuple[MixedLabelScopeEvidence, ...]:
    """Find exact text shared by local and global source labels."""
    if hashlib.sha256(source).hexdigest() != schematic_sha256:
        raise ValueError("Mixed label source differs from its bound digest")
    document = schematic_root(source)
    version = schematic_scalar(document.text, document.root, "version")
    if version != SUPPORTED_SCHEMATIC_VERSION:
        raise ValueError(f"Schematic format {version} is outside the supported label scope profile")
    anchors = label_anchors(document.text, document.root)
    if anchors.unsupported_reasons:
        raise ValueError("Schematic label anchors contain unsupported source records")
    groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for anchor in anchors.labels:
        if anchor.kind in {"label", "global_label"}:
            groups[anchor.text][anchor.kind].append(anchor.uuid)
    return tuple(
        MixedLabelScopeEvidence(
            schematic,
            schematic_sha256,
            tree_sha256,
            sheet_instance_path,
            netlist_sha256,
            kicad_version,
            label,
            tuple(sorted(kinds["label"])),
            tuple(sorted(kinds["global_label"])),
        )
        for label, kinds in sorted(groups.items())
        if kinds.get("label") and kinds.get("global_label")
    )
