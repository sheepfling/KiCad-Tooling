"""Compose source-bound PCB lint coverage report sections."""

from __future__ import annotations

from .design_lint_pcb_component_inventory_report import pcb_component_inventory_report_lines
from .design_lint_pcb_drc_report import pcb_drc_rule_coverage_report_lines
from .design_lint_pcb_layout_report import pcb_layout_report_lines
from .design_lint_pcb_measurement_report import pcb_measurement_report_lines
from .design_lint_pcb_thermal_via_report import pcb_thermal_via_report_lines
from .design_lint_report_models import DesignLintReport


def pcb_coverage_report_lines(report: DesignLintReport) -> list[str]:
    """Render typed PCB coverage records in the stable report order."""
    lines = pcb_measurement_report_lines(
        decoupling=report.pcb_decoupling,
        protection_path=report.pcb_protection_path,
        track_width=report.pcb_track_width,
        reference_plane=report.pcb_reference_plane,
        switching_loop=report.pcb_switching_loop,
    )
    lines.extend(
        pcb_drc_rule_coverage_report_lines(
            pair_rules=report.pcb_differential_pair_rules,
            signal_paths=report.pcb_signal_path_rules,
        )
    )
    lines.extend(
        pcb_layout_report_lines(
            keepouts=report.pcb_keepout_coverage,
            rf_antennas=report.pcb_rf_module_antenna_coverage,
            touch_clearance=report.pcb_touch_pad_clearance_coverage,
        )
    )
    lines.extend(pcb_thermal_via_report_lines(report.pcb_thermal_via_coverage))
    lines.extend(pcb_component_inventory_report_lines(report.pcb_component_inventory))
    return lines
