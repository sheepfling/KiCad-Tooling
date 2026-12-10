"""Render project-authored PCB thermal-pad via coverage evidence."""

from __future__ import annotations

from .pcb_thermal_via_checks import assess_pcb_thermal_via_layer_span
from .pcb_thermal_via_models import PcbThermalViaCoverageReport


def pcb_thermal_via_report_lines(coverage: PcbThermalViaCoverageReport) -> list[str]:
    """Format the captured thermal-via route without reimplementing its counts."""
    if coverage.status == "NOT_REQUESTED":
        return []

    lines = [
        (
            f"PCB thermal-pad via coverage: {coverage.status} "
            f"(mode: {coverage.mode or 'not configured'}; geometry/connectivity only)"
        )
    ]
    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )
    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native PCB snapshot: {coverage.snapshot_path} "
            f"(SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; pad {entry.pad}; net "
            f"{entry.observed_net or 'unassigned'}; footprint "
            f"{entry.observed_footprint or 'missing'}; radius "
            f"{entry.maximum_center_distance_um} um"
        )
        for span in entry.required_layer_spans:
            assessment = assess_pcb_thermal_via_layer_span(
                requirement_id=entry.id,
                pad=entry.pad,
                measurements=entry.measurements,
                span=span,
            )
            size_limits: list[str] = []
            if span.minimum_diameter_um is not None:
                size_limits.append(f"diameter >= {span.minimum_diameter_um} um")
            if span.minimum_drill_um is not None:
                size_limits.append(f"drill >= {span.minimum_drill_um} um")
            size_description = ", ".join(size_limits) or "no authored size minimum"
            containment_results: list[str] = []
            if span.minimum_vias_inside_pad_copper is not None:
                containment_results.append(
                    f"{assessment.center_inside_pad_copper_count} center-inside; "
                    f"{span.minimum_vias_inside_pad_copper} required"
                )
            if span.minimum_vias_fully_contained_in_pad_copper is not None:
                containment_results.append(
                    f"{assessment.fully_contained_via_count} full-diameter; "
                    f"{span.minimum_vias_fully_contained_in_pad_copper} required"
                )
            containment_description = (
                "; " + "; ".join(containment_results) if containment_results else ""
            )
            lines.append(
                f"    {span.start_layer} to {span.end_layer}: "
                f"{assessment.qualifying_via_count} connected within radius and size "
                f"({size_description}); {span.minimum_vias} required"
                f"{containment_description}"
            )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if coverage.issue is not None:
        lines.append(f"  Coverage issue: {coverage.issue}")
    lines.append("  Via coverage does not calculate temperature or establish thermal adequacy.")
    return lines
