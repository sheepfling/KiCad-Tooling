"""Typed source evidence and projection for PCB track-width findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_track_width_models import PcbTrackWidthCoverageEntry, PcbTrackWidthCoverageReport

RULE_ID: DesignLintRuleId = "pcb.minimum_track_width"


@dataclass(frozen=True, slots=True)
class PcbTrackWidthFindingEvidence:
    """A mapped width screen with its full source-bound measurement report."""

    report: PcbTrackWidthCoverageReport
    entry: PcbTrackWidthCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Track-width finding evidence requires scanned coverage")
        if self.entry not in self.report.entries:
            raise ValueError("Track-width finding must belong to the source report")
        if self.entry.status == "COMPLETE" and not any(
            item.below_minimum or item.above_maximum for item in self.entry.tracks
        ):
            raise ValueError("Track-width control coverage emits no finding")


def project_pcb_track_width_evidence(
    source: PcbTrackWidthFindingEvidence,
) -> CandidateEvidenceProjection:
    """Preserve the exact measured tracks and project-authored minimum."""
    entry = source.entry
    below = tuple(item for item in entry.tracks if item.below_minimum)
    measured_tracks = tuple(
        f"{item.track_uuid} {item.layer}: "
        f"{item.width_nm // 1000}.{item.width_nm % 1000:03d} um; "
        + (
            f"finished minimum {item.finished_minimum_width_nm} nm; "
            if entry.maximum_width_loss_nm is not None
            else ""
        )
        + (
            f"finished maximum {item.finished_maximum_width_nm} nm; "
            if entry.maximum_width_um is not None
            else ""
        )
        + f"minimum {item.minimum_width_um} um; "
        f"start {item.start_nm[0]},{item.start_nm[1]} nm; "
        f"end {item.end_nm[0]},{item.end_nm[1]} nm"
        + f"; net {item.net if item.net is not None else 'UNASSIGNED'}"
        + (f"; geometry {item.geometry_kind}" if item.geometry_kind else "")
        + (
            f"; midpoint {item.arc_mid_nm[0]},{item.arc_mid_nm[1]} nm; "
            f"arc length {item.arc_length_nm} nm"
            if item.arc_mid_nm is not None
            else ""
        )
        for item in entry.tracks
    )
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "net": (entry.net,),
            "minimum_track_width_um": (str(entry.minimum_width_um),),
            **(
                {
                    "authored_minimum_track_width_um": (str(entry.authored_minimum_width_um),),
                    "current_screen_basis": (entry.current_screen.basis,),
                    "current_screen_conditions": (entry.current_screen.conditions,),
                    "maximum_expected_current_a": (
                        str(entry.current_screen.maximum_expected_current_a),
                    ),
                    "current_width_bands_a_um": tuple(
                        f"{band.maximum_current_a} A: {band.minimum_width_um} um"
                        for band in entry.current_screen.bands
                    ),
                }
                if entry.current_screen is not None
                else {}
            ),
            **(
                {
                    "cross_section_basis": (entry.cross_section_screen.basis,),
                    "cross_section_conditions": (entry.cross_section_screen.conditions,),
                    "maximum_expected_current_a": (
                        str(entry.cross_section_screen.maximum_expected_current_a),
                    ),
                    "minimum_finished_copper_thickness_um": (
                        str(entry.cross_section_screen.minimum_finished_copper_thickness_um),
                    ),
                    **(
                        {
                            "maximum_current_density_a_per_mm2": (
                                str(entry.cross_section_screen.maximum_current_density_a_per_mm2),
                            )
                        }
                        if entry.cross_section_screen.maximum_current_density_a_per_mm2 is not None
                        else {}
                    ),
                    "cross_section_required_width_um": (
                        str(entry.cross_section_screen.required_finished_width_um),
                    ),
                    "authored_minimum_track_width_um": (str(entry.authored_minimum_width_um),),
                }
                if entry.cross_section_screen is not None
                else {}
            ),
            "measured_tracks": measured_tracks,
            "below_minimum_track_uuids": tuple(item.track_uuid for item in below),
            **(
                {
                    "maximum_track_width_um": (str(entry.maximum_width_um),),
                    "above_maximum_track_uuids": tuple(
                        item.track_uuid for item in entry.tracks if item.above_maximum
                    ),
                    "maximum_width_gain_nm": (str(entry.maximum_width_gain_nm or 0),),
                }
                if entry.maximum_width_um is not None
                else {}
            ),
            **({"width_gain_basis": (entry.width_gain_basis,)} if entry.width_gain_basis else {}),
            **(
                {
                    "dc_loss_basis": (entry.cross_section_screen.dc_loss.basis,),
                    "dc_loss_maximum_path_length_mm": (
                        str(entry.cross_section_screen.dc_loss.maximum_path_length_mm),
                    ),
                    "dc_loss_maximum_resistivity_nanoohm_m": (
                        str(entry.cross_section_screen.dc_loss.maximum_resistivity_nanoohm_m),
                    ),
                    "dc_loss_required_width_um": (
                        str(
                            entry.cross_section_screen.dc_loss.required_width_um(
                                entry.cross_section_screen.maximum_expected_current_a,
                                entry.cross_section_screen.minimum_finished_copper_thickness_um,
                            )
                        ),
                    ),
                    **(
                        {
                            "dc_loss_maximum_drop_v": (
                                str(entry.cross_section_screen.dc_loss.maximum_drop_v),
                            )
                        }
                        if entry.cross_section_screen.dc_loss.maximum_drop_v is not None
                        else {}
                    ),
                    **(
                        {
                            "dc_loss_maximum_loss_w": (
                                str(entry.cross_section_screen.dc_loss.maximum_loss_w),
                            )
                        }
                        if entry.cross_section_screen.dc_loss.maximum_loss_w is not None
                        else {}
                    ),
                }
                if entry.cross_section_screen is not None
                and entry.cross_section_screen.dc_loss is not None
                else {}
            ),
            "coverage_status": (entry.status,),
            "basis": (entry.basis,),
            "issues": entry.issues,
            **({"copper_layers": entry.copper_layers} if entry.copper_layers is not None else {}),
            **(
                {"geometry_kind": (entry.geometry_kind,)} if entry.geometry_kind is not None else {}
            ),
            **(
                {
                    "maximum_width_loss_nm": (str(entry.maximum_width_loss_nm),),
                    "width_loss_basis": (entry.width_loss_basis,),
                }
                if entry.maximum_width_loss_nm is not None and entry.width_loss_basis is not None
                else {}
            ),
            "metric": (
                "KiCad native track item GetWidth in integer nanometers compared "
                + "with the project-authored minimum",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbTrackWidthCandidate(Candidate):
    """Track-width finding retaining the full measurement source report."""

    source_evidence: PcbTrackWidthFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbTrackWidthFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbTrackWidthCandidate:
        projection = project_pcb_track_width_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_track_width_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Track-width evidence must match its source projection")
