"""Render typed PCB component inventory coverage sections."""

from __future__ import annotations

from .design_lint_pcb_board_only_report import board_only_footprint_report_lines
from .design_lint_pcb_required_fitted_reference_report import (
    required_fitted_reference_report_lines,
)
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport


def pcb_component_inventory_report_lines(
    inventory: PcbComponentInventoryCoverageReport,
) -> list[str]:
    lines: list[str] = []
    if inventory.status != "NOT_APPLICABLE":
        lines.append(
            f"PCB schematic component inventory: {inventory.status} "
            f"(mode: {inventory.mode or 'not configured'})"
        )
        if inventory.board_path is not None:
            lines.append(
                f"  Board: {inventory.board_path} "
                f"(SHA-256 {inventory.board_sha256 or 'unavailable'})"
            )
        if inventory.snapshot_path is not None:
            lines.append(
                f"  Native footprint inventory: {inventory.snapshot_path} "
                f"(SHA-256 {inventory.snapshot_sha256 or 'unavailable'}; "
                f"schema {inventory.snapshot_schema or 'unknown'}; "
                f"KiCad {inventory.kicad_version or 'unknown'})"
            )
        for item in inventory.missing_placements:
            lines.append(f"  Missing board footprint: {item.reference} ({item.assigned_footprint})")
        for item in inventory.footprint_mismatches:
            lines.append(
                f"  Footprint identity mismatch: {item.reference}; schematic "
                f"{item.assigned_footprint}; PCB {item.placed_footprint}"
            )
        if inventory.issue is not None:
            lines.append(f"  Coverage issue: {inventory.issue}")
    lines.extend(board_only_footprint_report_lines(inventory))
    lines.extend(required_fitted_reference_report_lines(inventory))
    return lines
