"""Source-bound evidence for undefined PCB net-class references."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_references import UndefinedNetclassReference, undefined_netclass_references

RULE_ID: Literal["pcb.undefined_netclass_reference"] = "pcb.undefined_netclass_reference"


@dataclass(frozen=True, slots=True)
class NetclassReferenceScan:
    source: SourceBoundPcbDrcProjectSettings
    references: tuple[UndefinedNetclassReference, ...] = field(init=False)
    reference_set: frozenset[UndefinedNetclassReference] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class reference evidence requires a reviewed KiCad version")
        references = undefined_netclass_references(self.source.document)
        object.__setattr__(self, "references", references)
        object.__setattr__(self, "reference_set", frozenset(references))


@dataclass(frozen=True, slots=True)
class NetclassReferenceEvidence:
    scan: NetclassReferenceScan
    reference: UndefinedNetclassReference

    def __post_init__(self) -> None:
        if self.reference not in self.scan.reference_set:
            raise ValueError("Net-class reference must match the source project")

    @property
    def source(self) -> SourceBoundPcbDrcProjectSettings:
        return self.scan.source


def _projection(source: NetclassReferenceEvidence) -> CandidateEvidenceProjection:
    ref = source.reference
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.project_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "reference_kind": (ref.kind,),
            "selector": (ref.selector,),
            "undefined_netclass": (ref.netclass,),
        },
    )


def _subject(source: NetclassReferenceEvidence) -> str:
    ref = source.reference
    return f"{source.source.project_path}#netclass {ref.kind} {ref.selector!r} -> {ref.netclass!r}"


def _message(source: NetclassReferenceEvidence) -> str:
    return (
        f"The explicit net-class {source.reference.kind} refers to an undefined class. "
        "Review the class definition and assignment; this check does not resolve "
        "pattern matches or establish routing constraints."
    )


@dataclass(frozen=True, slots=True)
class NetclassReferenceCandidate(Candidate):
    source_evidence: NetclassReferenceEvidence

    @classmethod
    def from_source(cls, source: NetclassReferenceEvidence) -> "NetclassReferenceCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = _projection(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != _subject(self.source_evidence)
            or self.message != _message(self.source_evidence)
            or self.evidence != projection.evidence
        ):
            raise ValueError("Net-class reference fields must match source evidence")
