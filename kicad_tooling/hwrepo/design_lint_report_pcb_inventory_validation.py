"""Reconcile PCB inventory findings with source-bound coverage."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_inventory_candidates import scan_pcb_inventory_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
    report_schema_is_at_least,
)
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport

_FINDING_MISMATCH = "PCB inventory findings must match source-bound coverage rows"
_RULE_IDS = frozenset(
    {
        "pcb.schematic_component_inventory",
        "pcb.schematic_pcb_dnp_mismatch",
        "pcb.schematic_pcb_value_mismatch",
        "pcb.schematic_pcb_pad_net_mismatch",
        "pcb.board_only_footprint",
        "pcb.required_fitted_reference",
    }
)


def validate_pcb_inventory_report_findings(
    coverage: PcbComponentInventoryCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
    schema_version: ReportSchemaVersion,
) -> None:
    """Replay exact inventory candidates for new reports, retaining old count checks."""
    if not complete:
        return
    if report_schema_is_at_least(schema_version, 44):
        validate_report_candidate_projection(
            findings,
            scan_pcb_inventory_candidates(coverage),
            _RULE_IDS,
            _FINDING_MISMATCH,
        )
        return

    _validate_legacy_inventory_finding_counts(coverage, findings)


def _validate_legacy_inventory_finding_counts(
    inventory: PcbComponentInventoryCoverageReport,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Keep count-only reconciliation for reports predating candidate replay."""
    if inventory.status == "COMPLETE":
        expected_inventory = len(inventory.missing_placements) + len(inventory.footprint_mismatches)
        actual_inventory = sum(
            finding.rule_id == "pcb.schematic_component_inventory" for finding in findings
        )
        if actual_inventory != expected_inventory:
            raise ValueError("PCB component inventory findings must match its comparison rows")

        expected_population = len(inventory.population_mismatches) + int(
            inventory.variant_population.status == "BLOCKED"
        )
        actual_population = sum(
            finding.rule_id == "pcb.schematic_pcb_dnp_mismatch" for finding in findings
        )
        if actual_population != expected_population:
            raise ValueError("PCB DNP findings must match their comparison rows")

        if inventory.value_comparison_status == "COMPLETE":
            expected_values = len(inventory.value_mismatches)
            actual_values = sum(
                finding.rule_id == "pcb.schematic_pcb_value_mismatch" for finding in findings
            )
            if actual_values != expected_values:
                raise ValueError("PCB value findings must match their comparison rows")

    board_only = inventory.board_only_footprint_coverage
    if board_only.status in {"COMPLETE", "BLOCKED"}:
        expected_board_only = len(board_only.footprints) if board_only.status == "COMPLETE" else 1
        actual_board_only = sum(
            finding.rule_id == "pcb.board_only_footprint" for finding in findings
        )
        if actual_board_only != expected_board_only:
            raise ValueError("Board-only footprint findings must match coverage rows")

    required = inventory.required_fitted_reference_coverage
    expected_required = (
        0
        if required.status == "DISABLED"
        else 1
        if required.status == "BLOCKED"
        else len(required.mismatches)
    )
    actual_required = sum(
        finding.rule_id == "pcb.required_fitted_reference" for finding in findings
    )
    if actual_required != expected_required:
        raise ValueError("Required fitted-reference findings must match coverage rows")
