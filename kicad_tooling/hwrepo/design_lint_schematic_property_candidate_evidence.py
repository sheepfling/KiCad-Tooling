"""Typed source records and stable findings for schematic property review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_property_checks import SchematicDuplicatePropertyConflict, SchematicPropertyName


@dataclass(frozen=True, slots=True)
class SchematicPropertyConflictCandidateEvidence:
    """One duplicate-property conflict bound to its schematic and netlist sources."""

    rule_id: DesignLintRuleId
    property_name: SchematicPropertyName
    conflict: SchematicDuplicatePropertyConflict
    reference: str
    native_netlist_property: str | None
    native_property_matches_last: bool | None
    kicad_version: str
    supported_kicad_versions: tuple[str, ...]
    schematic: str
    schematic_sha256: str
    sheet_instance_path: str
    sheet_path: tuple[str, ...]
    schematic_root: str
    schematic_root_sha256: str
    schematic_tree_sha256: str
    netlist_sha256: str | None


@dataclass(frozen=True, slots=True)
class SchematicPropertyIncompleteCandidateEvidence:
    """An incomplete scan that must remain visible as a review candidate."""

    rule_id: DesignLintRuleId
    property_name: SchematicPropertyName
    schematic: str
    expected_schematic_sha256: str | None
    netlist_sha256: str | None
    kicad_version: str
    supported_kicad_versions: tuple[str, ...]
    issue: str


SchematicPropertyCandidateEvidence: TypeAlias = (
    SchematicPropertyConflictCandidateEvidence | SchematicPropertyIncompleteCandidateEvidence
)
_UNAVAILABLE = "<unavailable>"


def project_schematic_property_candidate_evidence(
    source: SchematicPropertyCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project typed schematic-property evidence into stable report fields."""
    if isinstance(source, SchematicPropertyIncompleteCandidateEvidence):
        return CandidateEvidenceProjection(
            rule_id=source.rule_id,
            evidence={
                "scan_state": ("incomplete",),
                "schematic": (source.schematic,),
                "expected_schematic_sha256": (
                    source.expected_schematic_sha256
                    if source.expected_schematic_sha256 is not None
                    else _UNAVAILABLE,
                ),
                "netlist_sha256": (source.netlist_sha256 or _UNAVAILABLE,),
                "kicad_version": (source.kicad_version,),
                "supported_kicad_versions": source.supported_kicad_versions,
                "issue": (source.issue,),
            },
        )
    property_key = source.property_name.lower()
    return CandidateEvidenceProjection(
        rule_id=source.rule_id,
        evidence={
            "scan_state": ("complete",),
            "reference": (source.reference,),
            "symbol_uuid": (source.conflict.symbol_uuid,),
            f"{property_key}_property_texts": source.conflict.values,
            f"native_netlist_{property_key}": (
                source.native_netlist_property
                if source.native_netlist_property is not None
                else _UNAVAILABLE,
            ),
            "kicad_version": (source.kicad_version,),
            "supported_kicad_versions": source.supported_kicad_versions,
            f"native_{property_key}_matches_last_property": (
                str(source.native_property_matches_last).lower()
                if source.native_property_matches_last is not None
                else _UNAVAILABLE,
            ),
            "schematic": (source.schematic,),
            "schematic_sha256": (source.schematic_sha256,),
            "sheet_instance_path": (source.sheet_instance_path,),
            "sheet_path": (" / ".join(source.sheet_path),),
            "schematic_root": (source.schematic_root,),
            "schematic_root_sha256": (source.schematic_root_sha256,),
            "schematic_tree_sha256": (source.schematic_tree_sha256,),
            "netlist_sha256": (source.netlist_sha256 or _UNAVAILABLE,),
        },
    )


@dataclass(frozen=True, slots=True)
class SchematicPropertyCandidate(Candidate):
    """A stable finding that retains and revalidates its typed source evidence."""

    source_evidence: SchematicPropertyCandidateEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SchematicPropertyCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> SchematicPropertyCandidate:
        projection = project_schematic_property_candidate_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_schematic_property_candidate_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Schematic property candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError(
                "Schematic property candidate fields must match their typed projection"
            )
