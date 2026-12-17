"""Source-bound evidence for rectangular solder-paste aperture dimensions."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_paste_aperture_geometry import rectangular_paste_dimensions
from .pcb_paste_aperture_models import PcbPasteApertureMap, PcbPasteApertureRequirement
from .pcb_paste_aperture_source import rectangular_paste_source

RULE_ID: Literal["pcb.paste_aperture_outside_range"] = "pcb.paste_aperture_outside_range"


@dataclass(frozen=True, slots=True)
class PasteApertureEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbPasteApertureRequirement
    map: PcbPasteApertureMap

    def measurement(self) -> tuple[tuple[int, int], int, int, tuple[int, int]]:
        size, margin, ratio = rectangular_paste_source(
            self.source.document, self.requirement.pad, self.requirement.footprint
        )
        return size, margin, ratio, rectangular_paste_dimensions(size, margin, ratio)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Paste aperture requires a reviewed KiCad version")
        if self.requirement not in self.map.requirements:
            raise ValueError("Paste aperture requires a mapped pad")
        *_, (x, y) = self.measurement()
        r = self.requirement
        if r.minimum_x_nm <= x <= r.maximum_x_nm and r.minimum_y_nm <= y <= r.maximum_y_nm:
            raise ValueError("Paste aperture evidence requires an out-of-range dimension")


def project_paste_aperture(source: PasteApertureEvidence) -> CandidateEvidenceProjection:
    size, margin, ratio, aperture = source.measurement()
    r = source.requirement
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "pad": (r.pad,),
            "footprint": (r.footprint,),
            "requirement_map_sha256": (digest_bytes(source.map.model_dump_json().encode()),),
            "requirement_basis": (source.map.basis,),
            "copper_size_nm": tuple(map(str, size)),
            "effective_margin_nm": (str(margin),),
            "effective_ratio_ppm": (str(ratio),),
            "aperture_size_nm": tuple(map(str, aperture)),
            "x_bounds_nm": (str(r.minimum_x_nm), str(r.maximum_x_nm)),
            "y_bounds_nm": (str(r.minimum_y_nm), str(r.maximum_y_nm)),
        },
    )


@dataclass(frozen=True, slots=True)
class PasteApertureCandidate(Candidate):
    source_evidence: PasteApertureEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_paste_aperture(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Paste aperture fields must match their source-bound projection")
