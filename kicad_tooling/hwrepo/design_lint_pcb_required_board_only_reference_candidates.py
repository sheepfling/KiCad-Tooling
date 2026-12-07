"""Translate authored board-only PCB reference coverage into lint candidates."""

from __future__ import annotations

from .design_lint_pcb_required_board_only_candidate_evidence import (
    PcbBlockedRequiredBoardOnlyReferenceCandidate,
    PcbBlockedRequiredBoardOnlyReferenceEvidence,
    PcbRequiredBoardOnlyReferenceCandidate,
    PcbRequiredBoardOnlyReferenceEvidence,
)
from .design_lint_types import Candidate
from .pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
    PcbComponentInventorySourceReceipt,
)


def pcb_required_board_only_reference_candidates(
    report: PcbComponentInventoryCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Emit exact findings or one blocked-coverage candidate for the authored map."""
    if report is None:
        return ()
    coverage = report.required_board_only_reference_coverage
    if coverage.status == "DISABLED":
        return ()
    if coverage.status == "BLOCKED":
        return (
            PcbBlockedRequiredBoardOnlyReferenceCandidate.from_source_evidence(
                PcbBlockedRequiredBoardOnlyReferenceEvidence(report),
                subject="project-required board-only reference comparison unavailable",
                message=(
                    "The configured board-only requirement could not be checked against "
                    "source-bound native schematic and PCB evidence. No conclusion is available."
                ),
            ),
        )

    receipt = PcbComponentInventorySourceReceipt.from_coverage_report(report)
    return tuple(
        PcbRequiredBoardOnlyReferenceCandidate.from_source_evidence(
            PcbRequiredBoardOnlyReferenceEvidence(item, coverage, receipt),
            subject=(f"{item.reference}: required board-only PCB reference does not match source"),
            message=(
                "The project explicitly requires this exact reference and footprint on the PCB, "
                "with no same-reference schematic component. Review the listed differences, "
                "then correct the source or the independently approved requirement. "
                + (
                    "The authored circular NPTH centers and drill diameters are also compared "
                    "against native drill inventory. "
                    if item.hole_mismatches
                    else ""
                )
                + "This check does not infer mechanical intent from reference prefixes or "
                "footprint names."
            ),
        )
        for item in coverage.mismatches
    )
