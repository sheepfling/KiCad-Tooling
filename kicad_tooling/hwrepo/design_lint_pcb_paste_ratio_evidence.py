"""Source-bound evidence for reviewed solder-paste ratios."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_paste_ratio_models import PcbPasteRatioMap
from .pcb_paste_ratio_source import paste_ratio_settings

RULE_ID: Literal["pcb.paste_ratio_outside_range"] = "pcb.paste_ratio_outside_range"
DEFAULTS = {"10.0.0": 0, "10.0.5": 0}


@dataclass(frozen=True, slots=True)
class PasteRatioEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbPasteRatioMap
    endpoint: str | None = None

    def setting(self) -> tuple[int | None, str]:
        board, overrides = paste_ratio_settings(self.source.document)
        if self.endpoint is None:
            return board, "setup/pad_to_paste_clearance_ratio"
        matches = [
            (value, origin) for endpoint, value, origin in overrides if endpoint == self.endpoint
        ]
        if len(matches) != 1:
            raise ValueError("Paste ratio endpoint must resolve uniquely")
        value, origin = matches[0]
        return value, f"{origin}/solder_paste_margin_ratio"

    @property
    def effective(self) -> int:
        value, _ = self.setting()
        return DEFAULTS[self.source.kicad_version] if value is None else value

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULTS:
            raise ValueError("Paste ratio requires a reviewed KiCad version")
        if self.requirement.accepts(self.effective):
            raise ValueError("Paste ratio evidence requires an out-of-range value")


def project_paste_ratio(source: PasteRatioEvidence) -> CandidateEvidenceProjection:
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
            "minimum_ratio_ppm": (str(source.requirement.minimum_ratio_ppm),),
            "maximum_ratio_ppm": (str(source.requirement.maximum_ratio_ppm),),
            "configured_ratio_ppm": ("NOT_EXPLICIT" if value is None else str(value),),
            "effective_ratio_ppm": (str(source.effective),),
        },
    )


@dataclass(frozen=True, slots=True)
class PasteRatioCandidate(Candidate):
    source_evidence: PasteRatioEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_paste_ratio(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Paste ratio fields must match their source-bound projection")
