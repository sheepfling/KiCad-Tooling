"""Source-bound evidence for nominal board thickness range review."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_board_thickness_models import PcbBoardThicknessMap
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings, configured_board_thickness_nm

RULE_ID: Literal["pcb.board_thickness_outside_range"] = "pcb.board_thickness_outside_range"


@dataclass(frozen=True, slots=True)
class BoardThicknessEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbBoardThicknessMap

    @property
    def thickness_nm(self) -> int:
        value = configured_board_thickness_nm(self.source.document)
        if value is None:
            raise ValueError("Board thickness evidence requires an explicit saved thickness")
        return value

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Board thickness evidence requires a reviewed KiCad version")
        if self.requirement.accepts_thickness(self.thickness_nm):
            raise ValueError("Board thickness evidence requires an out-of-range thickness")


def project_board_thickness(source: BoardThicknessEvidence) -> CandidateEvidenceProjection:
    lower, upper = source.requirement.thickness_interval_nm(source.thickness_nm)
    tolerance = source.requirement.fabrication_tolerance
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": ("general/thickness",),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json(exclude_none=True).encode("utf-8")),
            ),
            "requirement_basis": (source.requirement.basis,),
            "minimum_thickness_nm": (str(source.requirement.minimum_thickness_nm),),
            "maximum_thickness_nm": (str(source.requirement.maximum_thickness_nm),),
            "configured_thickness_nm": (str(source.thickness_nm),),
            **(
                {
                    "finished_thickness_minimum_nm": (str(lower),),
                    "finished_thickness_maximum_nm": (str(upper),),
                    "fabrication_tolerance_basis": (tolerance.basis,),
                }
                if tolerance is not None
                else {}
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class BoardThicknessCandidate(Candidate):
    source_evidence: BoardThicknessEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_board_thickness(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Board thickness fields must match their source-bound projection")
