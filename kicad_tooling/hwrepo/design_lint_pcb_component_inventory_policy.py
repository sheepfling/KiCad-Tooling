"""Bind fitted-reference coverage to the active authored requirement map."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_pcb_coverage_common import PcbRuleMode
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_required_fitted_reference_checks import required_fitted_reference_map_sha256
from .pcb_required_fitted_reference_models import (
    PcbRequiredFittedReferenceCoverage,
    PcbRequiredFittedReferenceMap,
)


def bind_required_fitted_reference_map(
    report: PcbComponentInventoryCoverageReport | None,
    *,
    requirements: PcbRequiredFittedReferenceMap | None,
    mode: PcbRuleMode,
) -> PcbComponentInventoryCoverageReport:
    """Block fitted-reference results prepared for a different policy map."""
    current = report or PcbComponentInventoryCoverageReport()
    if mode == "off":
        coverage = PcbRequiredFittedReferenceCoverage()
    else:
        current_map_sha256 = (
            None if requirements is None else required_fitted_reference_map_sha256(requirements)
        )
        supplied = current.required_fitted_reference_coverage
        if requirements is None and supplied.status == "BLOCKED" and supplied.map_sha256 is None:
            return current
        if (
            requirements is not None
            and supplied.status in {"COMPLETE", "BLOCKED"}
            and supplied.map_sha256 == current_map_sha256
        ):
            return current

        issue = (
            "The enabled rule has no current project-authored fitted-reference map"
            if requirements is None
            else "Fitted-reference coverage does not bind the current project-authored map"
            if supplied.map_sha256 != current_map_sha256
            else "Source-bound native fitted-reference coverage was not supplied"
        )
        coverage = PcbRequiredFittedReferenceCoverage(
            status="BLOCKED",
            mode=mode,
            map_sha256=current_map_sha256,
            issue=issue,
        )
    return current.model_copy(update={"required_fitted_reference_coverage": coverage})


def bind_component_inventory_source_identity(
    report: PcbComponentInventoryCoverageReport | None,
    *,
    netlist_sha256: str | None,
    source_hashes: Mapping[str, str],
) -> PcbComponentInventoryCoverageReport | None:
    """Block complete PCB inventory comparisons that use stale source identity."""
    if report is None or report.status != "COMPLETE":
        return report

    issues: list[str] = []
    if report.netlist_sha256 != netlist_sha256:
        issues.append("PCB component inventory does not bind the current native netlist")
    if not source_hashes:
        issues.append(
            "PCB component inventory board freshness cannot be verified because current source hashes are unavailable"
        )
    else:
        current_board_sha256 = (
            None if report.board_path is None else source_hashes.get(report.board_path)
        )
        if current_board_sha256 is None:
            issues.append("Current source hashes do not include the inventory board source")
        elif current_board_sha256 != report.board_sha256:
            issues.append("PCB component inventory board digest differs from the current source")
    if not issues:
        return report

    issue = "; ".join(issues)
    value_status = report.value_comparison_status
    value_issue = report.value_comparison_issue
    value_mismatches = report.value_mismatches
    if value_status == "COMPLETE":
        value_status = "BLOCKED"
        value_issue = issue
        value_mismatches = ()

    pad_net_status = report.pad_net_comparison_status
    pad_net_issue = report.pad_net_comparison_issue
    pad_net_mismatches = report.pad_net_mismatches
    if pad_net_status == "COMPLETE":
        pad_net_status = "BLOCKED"
        pad_net_issue = issue
        pad_net_mismatches = ()

    variant_population = report.variant_population
    if variant_population.status == "COMPLETE":
        variant_population = variant_population.model_copy(
            update={"status": "BLOCKED", "evidence": (), "issue": issue}
        )

    board_only = report.board_only_footprint_coverage
    if board_only.status == "COMPLETE":
        board_only = board_only.model_copy(
            update={"status": "BLOCKED", "footprints": (), "issue": issue}
        )

    required_fitted = report.required_fitted_reference_coverage
    if required_fitted.status == "COMPLETE":
        required_fitted = required_fitted.model_copy(
            update={
                "status": "BLOCKED",
                "requirement_count": 0,
                "mismatches": (),
                "issue": issue,
            }
        )

    return report.model_copy(
        update={
            "status": "BLOCKED",
            "missing_placements": (),
            "footprint_mismatches": (),
            "population_mismatches": (),
            "variant_population": variant_population,
            "value_comparison_status": value_status,
            "value_mismatches": value_mismatches,
            "value_comparison_issue": value_issue,
            "pad_net_comparison_status": pad_net_status,
            "pad_net_mismatches": pad_net_mismatches,
            "pad_net_comparison_issue": pad_net_issue,
            "board_only_footprint_coverage": board_only,
            "required_fitted_reference_coverage": required_fitted,
            "issue": issue,
        }
    )
