"""Source-bound evidence for reviewed solder-paste margins."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_paste_margin_models import PcbPasteMarginMap
from .pcb_paste_margin_source import paste_margin_settings

RULE_ID: Literal["pcb.paste_margin_outside_range"] = "pcb.paste_margin_outside_range"
DEFAULTS = {"10.0.0": 0, "10.0.5": 0}


@dataclass(frozen=True, slots=True)
class PasteMarginEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbPasteMarginMap
    endpoint: str | None = None

    def setting(self) -> tuple[int | None, str]:
        board, overrides = paste_margin_settings(self.source.document)
        if self.endpoint is None:
            return board, "setup/pad_to_paste_clearance"
        matches = [
            (value, origin) for endpoint, value, origin in overrides if endpoint == self.endpoint
        ]
        if len(matches) != 1:
            raise ValueError("Paste margin endpoint must resolve uniquely")
        value, origin = matches[0]
        return value, f"{origin}/solder_paste_margin"

    @property
    def effective(self) -> int:
        value, _ = self.setting()
        return DEFAULTS[self.source.kicad_version] if value is None else value

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULTS:
            raise ValueError("Paste margin requires a reviewed KiCad version")
        if self.requirement.accepts(self.effective):
            raise ValueError("Paste margin evidence requires an out-of-range value")


def project_paste_margin(source: PasteMarginEvidence) -> CandidateEvidenceProjection:
    value, path = source.setting()
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": (path,),
            **({"pad_endpoint": (source.endpoint,)} if source.endpoint is not None else {}),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode()),
            ),
            "requirement_basis": (source.requirement.basis,),
            "minimum_margin_nm": (str(source.requirement.minimum_margin_nm),),
            "maximum_margin_nm": (str(source.requirement.maximum_margin_nm),),
            "configured_margin_nm": ("NOT_EXPLICIT" if value is None else str(value),),
            "effective_margin_nm": (str(source.effective),),
        },
    )


@dataclass(frozen=True, slots=True)
class PasteMarginCandidate(Candidate):
    source_evidence: PasteMarginEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_paste_margin(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Paste margin fields must match their source-bound projection")
