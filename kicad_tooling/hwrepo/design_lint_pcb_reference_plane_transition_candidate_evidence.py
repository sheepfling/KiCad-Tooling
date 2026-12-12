"""Source-bound evidence for mapped reference-net transition review candidates."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_reference_plane_models import (
    PcbReferencePlaneCoverageEntry,
    PcbReferencePlaneCoverageReport,
)
from .pcb_reference_plane_transitions import (
    PcbReferencePlaneTransitionCase,
    pcb_reference_plane_transition_cases,
)

RULE_ID: DesignLintRuleId = "pcb.reference_plane_net_transition"


@dataclass(frozen=True, slots=True)
class PcbReferencePlaneTransitionFindingEvidence:
    """A transition case bound to the complete native plane-coverage report."""

    report: PcbReferencePlaneCoverageReport
    entry: PcbReferencePlaneCoverageEntry
    case: PcbReferencePlaneTransitionCase

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Reference-net transition evidence requires a scanned source report")
        if self.entry not in self.report.entries:
            raise ValueError("Reference-net transition entry must belong to the source report")
        if self.entry.transition_minimum_aggregate_coverage_um is None:
            raise ValueError("Reference-net transition evidence requires an authored threshold")
        if self.case not in pcb_reference_plane_transition_cases(self.entry):
            raise ValueError("Reference-net transition case must match its source measurements")


def _fraction_text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def project_pcb_reference_plane_transition_evidence(
    source: PcbReferencePlaneTransitionFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project exact aggregate fill evidence and native source identities."""
    entry, case = source.entry, source.case
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "requirement_id": (entry.id,),
            "basis": (entry.basis,),
            "signal_net": (entry.signal_net,),
            "signal_layer": (case.signal_layer,) if case.signal_layer else (),
            "reference_layer": (case.reference_layer,) if case.reference_layer else (),
            "expected_reference_net": (entry.reference_net,),
            "alternate_reference_net": (
                (case.alternate_reference_net,) if case.alternate_reference_net else ()
            ),
            "minimum_aggregate_coverage_um": (str(case.minimum_aggregate_coverage_um),),
            "expected_net_aggregate_centerline_coverage_nm": (
                _fraction_text(case.expected_coverage_nm),
            ),
            "alternate_net_aggregate_centerline_coverage_nm": (
                _fraction_text(case.alternate_coverage_nm),
            ),
            "track_uuids": case.track_uuids,
            "transition_coverage_issues": case.issues,
            "coverage_status": (source.report.status, source.entry.status),
            "map_sha256": (source.report.map_sha256,) if source.report.map_sha256 else (),
            "board_path": (source.report.board_path,) if source.report.board_path else (),
            "board_sha256": (source.report.board_sha256,) if source.report.board_sha256 else (),
            "snapshot_path": (
                (source.report.snapshot_path,) if source.report.snapshot_path else ()
            ),
            "snapshot_sha256": (
                (source.report.snapshot_sha256,) if source.report.snapshot_sha256 else ()
            ),
            "probe_sha256": (source.report.probe_sha256,) if source.report.probe_sha256 else (),
            "kicad_version": (source.report.kicad_version,) if source.report.kicad_version else (),
            "image": (source.report.image,) if source.report.image else (),
            "netlist_sha256": (
                (source.report.netlist_sha256,) if source.report.netlist_sha256 else ()
            ),
            "interpretation": (
                (
                    "Exact per-net filled-zone centerline coverage is aggregated across one "
                    "connected component of project-mapped native track items. A branched "
                    "component can combine separate branches; this is a review prompt, not proof "
                    "of a local transition or electrical fault."
                ),
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbReferencePlaneTransitionCandidate(Candidate):
    """A mapped route merits review because adjacent fill spans multiple nets."""

    source_evidence: PcbReferencePlaneTransitionFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbReferencePlaneTransitionFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbReferencePlaneTransitionCandidate:
        projection = project_pcb_reference_plane_transition_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_reference_plane_transition_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Reference-net transition evidence must match its source projection")
