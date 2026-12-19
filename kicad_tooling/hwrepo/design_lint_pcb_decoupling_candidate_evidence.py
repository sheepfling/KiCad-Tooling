"""Typed source evidence and projection for PCB decoupling findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_decoupling_models import PcbDecouplingCoverageEntry, PcbDecouplingCoverageReport

RULE_ID: DesignLintRuleId = "pcb.decoupling_proximity"


@dataclass(frozen=True, slots=True)
class PcbDecouplingFindingEvidence:
    """A mapped capacitor comparison and its source-bound board report."""

    report: PcbDecouplingCoverageReport
    entry: PcbDecouplingCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Decoupling finding evidence requires scanned coverage")
        if self.entry not in self.report.entries:
            raise ValueError("Decoupling finding must belong to the source report")
        if self.entry.status == "COMPLETE" and self.entry.max_distance_um is not None:
            raise ValueError("Bounded complete decoupling coverage emits no finding")


def project_pcb_decoupling_evidence(
    source: PcbDecouplingFindingEvidence,
) -> CandidateEvidenceProjection:
    """Preserve candidate measurements and the existing review boundaries."""
    entry = source.entry
    measured: list[str] = []
    for candidate in entry.candidates:
        distance = (
            "unavailable"
            if candidate.distance_nm is None
            else f"{candidate.distance_nm // 1000}.{candidate.distance_nm % 1000:03d} um"
        )
        via_distance = (
            "unavailable"
            if candidate.return_via_distance_nm is None
            else f"{candidate.return_via_distance_nm // 1000}.{candidate.return_via_distance_nm % 1000:03d} um"
        )
        via_id = candidate.nearest_return_via_id or "unavailable"
        state = "eligible" if candidate.eligible else "not eligible"
        measured.append(
            f"{candidate.reference}: supply-pad distance {distance}; "
            f"connected return vias {candidate.connected_return_via_count}; "
            f"nearest return via {via_id} at {via_distance}; {state}"
        )
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            **(
                {"minimum_bank_return_via_spacing_um": (str(entry.min_bank_return_via_spacing_um),)}
                if entry.min_bank_return_via_spacing_um is not None
                else {}
            ),
            **({"require_same_side": ("true",)} if entry.require_same_side else {}),
            **(
                {
                    "placement_sides": tuple(
                        f"{candidate.reference}: IC {candidate.ic_side or 'unavailable'}, "
                        f"capacitor {candidate.capacitor_side or 'unavailable'}"
                        for candidate in entry.candidates
                    )
                }
                if entry.require_same_side or entry.require_return_via_mounting_side
                else {}
            ),
            **(
                {
                    "max_direct_return_via_track_length_um": (
                        str(entry.max_direct_return_via_track_length_um),
                    )
                }
                if entry.max_direct_return_via_track_length_um is not None
                else {}
            ),
            **(
                {
                    "min_direct_return_via_track_width_um": (
                        str(entry.min_direct_return_via_track_width_um),
                    )
                }
                if entry.min_direct_return_via_track_width_um is not None
                else {}
            ),
            **(
                {
                    "direct_return_via_tracks": tuple(
                        f"{candidate.reference}: {candidate.direct_return_via_track or 'unavailable'}; "
                        f"layer {candidate.direct_return_via_track_layer or 'unavailable'}; "
                        f"width {candidate.direct_return_via_track_width_nm} nm; "
                        f"length squared {candidate.direct_return_via_track_length_squared_nm2} nm^2"
                        for candidate in entry.candidates
                    )
                }
                if entry.require_direct_return_via_track
                else {}
            ),
            **(
                {
                    "return_via_mounting_side": tuple(
                        f"{candidate.reference}: "
                        + (
                            "–".join(candidate.nearest_return_via_span)
                            if candidate.nearest_return_via_span
                            else "unavailable"
                        )
                        for candidate in entry.candidates
                    )
                }
                if entry.require_return_via_mounting_side
                else {}
            ),
            **(
                {"pad_distance_mode": (entry.pad_distance_mode,)}
                if entry.pad_distance_mode != "nearest"
                else {}
            ),
            **(
                {
                    "minimum_distinct_bank_return_vias": (
                        str(entry.min_distinct_bank_return_vias),
                    ),
                    "bank_nearby_return_via_ids": tuple(
                        sorted(
                            {
                                via
                                for candidate in entry.candidates
                                if candidate.reference in entry.selected_capacitors
                                for via in candidate.nearby_return_via_ids
                            }
                        )
                    ),
                    "bank_nearby_return_via_centers_nm": tuple(
                        sorted(
                            {
                                f"{x},{y}"
                                for candidate in entry.candidates
                                if candidate.reference in entry.selected_capacitors
                                for x, y in candidate.nearby_return_via_centers_nm
                            }
                        )
                    ),
                }
                if entry.min_distinct_bank_return_vias is not None
                else {}
            ),
            **(
                {"minimum_capacitors": (str(entry.minimum_capacitors),)}
                if entry.minimum_capacitors is not None
                else {}
            ),
            **(
                {
                    "minimum_selection_candidates": tuple(
                        f"{candidate.reference} ({'selected' if candidate.reference in entry.selected_capacitors else 'not selected'}): "
                        + ("; ".join(candidate.issues) or "no individual issues")
                        for candidate in entry.candidates
                    )
                }
                if entry.selection == "minimum"
                else {}
            ),
            **(
                {"return_via_spans": tuple(f"{a}–{b}" for a, b in entry.return_via_spans)}
                if entry.return_via_spans is not None
                else {}
            ),
            **(
                {"return_via_kinds": entry.return_via_kinds}
                if entry.return_via_kinds is not None
                else {}
            ),
            **(
                {
                    "minimum_nearby_return_vias": (str(entry.min_return_vias_within_distance),),
                    "candidate_nearby_return_via_ids": tuple(
                        f"{candidate.reference}: {','.join(candidate.nearby_return_via_ids) or 'none'}"
                        for candidate in entry.candidates
                    ),
                }
                if entry.min_return_vias_within_distance is not None
                else {}
            ),
            **(
                {"maximum_combined_center_distance_um": (str(entry.max_combined_pad_distance_um),)}
                if entry.max_combined_pad_distance_um is not None
                else {}
            ),
            **(
                {
                    "candidate_combined_pad_distance_terms_nm2": tuple(
                        f"{candidate.reference}: supply={candidate.distance_squared_nm2}, return={candidate.return_pad_distance_squared_nm2}"
                        for candidate in entry.candidates
                    ),
                }
                if entry.max_combined_pad_distance_um is not None
                else {}
            ),
            **(
                {
                    "maximum_return_pad_distance_um": (str(entry.max_return_pad_distance_um),),
                    "candidate_return_pad_distances_nm2": tuple(
                        f"{candidate.reference}: {candidate.return_pad_distance_squared_nm2 if candidate.return_pad_distance_squared_nm2 is not None else 'unavailable'}"
                        for candidate in entry.candidates
                    ),
                }
                if entry.max_return_pad_distance_um is not None
                else {}
            ),
            "ic_supply_pad": (entry.ic_supply_pad,),
            "ic_return_pad": (entry.ic_return_pad,),
            "supply_net": (entry.ic_supply_net,),
            "return_net": (entry.ic_return_net,),
            "selection": (entry.selection,),
            "maximum_center_distance_um": (
                "not configured" if entry.max_distance_um is None else str(entry.max_distance_um),
            ),
            "maximum_return_via_distance_um": (
                "not configured"
                if entry.max_return_via_distance_um is None
                else str(entry.max_return_via_distance_um),
            ),
            "selected_capacitors": entry.selected_capacitors,
            "candidate_distances": tuple(measured),
            "issues": entry.issues
            + tuple(issue for candidate in entry.candidates for issue in candidate.issues),
            "distance_basis": (
                "Maximum Euclidean distance across native physical centers for the mapped pad numbers"
                if entry.pad_distance_mode == "farthest"
                else "Euclidean distance between exactly one distinct native center per mapped pad number"
                if entry.pad_distance_mode == "single"
                else "Euclidean distance between native IC supply-pad center and native capacitor supply-pad center",
            ),
            "return_via_distance_basis": (
                "Euclidean distance from the native capacitor return-pad center to a via listed in that pad's native copper-connectivity component",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbDecouplingCandidate(Candidate):
    """Decoupling finding retaining its exact candidate set and native report."""

    source_evidence: PcbDecouplingFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbDecouplingFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbDecouplingCandidate:
        projection = project_pcb_decoupling_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_decoupling_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Decoupling evidence must match its source projection")
