"""Source-bound evidence for an authored copper stack."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_copper_stack_models import PcbCopperStackMap
from .pcb_copper_stack_source import configured_copper_stack
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings

RULE_ID: Literal["pcb.copper_stack_mismatch"] = "pcb.copper_stack_mismatch"


@dataclass(frozen=True, slots=True)
class CopperStackEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbCopperStackMap

    @property
    def observed(self) -> tuple[str, ...]:
        return configured_copper_stack(self.source.document)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Copper-stack evidence requires a reviewed KiCad version")
        if self.observed == self.requirement.copper_layers:
            raise ValueError("Copper-stack evidence requires a mismatch")


def project_copper_stack(source: CopperStackEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": ("layers",),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode("utf-8")),
            ),
            "requirement_basis": (source.requirement.basis,),
            "required_copper_layers": source.requirement.copper_layers,
            "observed_copper_layers": source.observed,
        },
    )


@dataclass(frozen=True, slots=True)
class CopperStackCandidate(Candidate):
    source_evidence: CopperStackEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_copper_stack(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Copper-stack fields must match their source-bound projection")
