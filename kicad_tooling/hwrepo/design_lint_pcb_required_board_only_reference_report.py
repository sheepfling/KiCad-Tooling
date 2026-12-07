"""Report validation and text rendering for required board-only references."""

from __future__ import annotations

from collections.abc import Sequence

from .design_lint_finding_models import DesignLintFinding
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport


def validate_required_board_only_reference_findings(
    inventory: PcbComponentInventoryCoverageReport,
    findings: Sequence[DesignLintFinding],
) -> None:
    """Require report findings to account for every mismatch or blocked map."""
    coverage = inventory.required_board_only_reference_coverage
    expected = (
        0
        if coverage.status == "DISABLED"
        else 1
        if coverage.status == "BLOCKED"
        else len(coverage.mismatches)
    )
    actual = sum(item.rule_id == "pcb.required_board_only_reference" for item in findings)
    if actual != expected:
        raise ValueError("Required board-only-reference findings must match coverage rows")


def required_board_only_reference_report_lines(
    inventory: PcbComponentInventoryCoverageReport,
) -> list[str]:
    """Render the exact authored requirement coverage and source mismatches."""
    coverage = inventory.required_board_only_reference_coverage
    if coverage.status == "DISABLED":
        return []
    lines = [
        (
            "PCB required board-only-reference check: "
            f"{coverage.status} (mode: {coverage.mode}; requirements: {coverage.requirement_count})"
        )
    ]
    for item in coverage.mismatches:
        lines.append(
            f"  {item.reference}: "
            + ", ".join(item.violations)
            + f" (expected {item.expected_footprint})"
        )
        for hole in item.hole_mismatches:
            lines.append(
                f"    hole {hole.requirement_id}: {hole.violation}"
                + (
                    " (native IDs: " + ", ".join(hole.native_hole_ids) + ")"
                    if hole.native_hole_ids
                    else ""
                )
            )
    if coverage.issue is not None:
        lines.append(f"  Coverage issue: {coverage.issue}")
    return lines
