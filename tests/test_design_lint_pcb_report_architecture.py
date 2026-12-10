"""Keep PCB text-report ownership aligned with typed coverage data."""

from __future__ import annotations

import ast
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    design_lint_pcb_component_inventory_report,
    design_lint_pcb_drc_report,
    design_lint_pcb_layout_report,
    design_lint_pcb_measurement_report,
    design_lint_pcb_report,
)
from kicad_tooling.hwrepo.pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCoverageReport
from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbSignalPathRuleCoverageReport,
)
from kicad_tooling.hwrepo.pcb_keepout_models import PcbKeepoutCoverageReport
from kicad_tooling.hwrepo.pcb_protection_path_models import PcbProtectionPathCoverageReport
from kicad_tooling.hwrepo.pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from kicad_tooling.hwrepo.pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from kicad_tooling.hwrepo.pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_pcb_report_coordinator_uses_typed_section_owners_in_stable_order() -> None:
    path = HWREPO / "design_lint_pcb_report.py"
    module = ast.parse(path.read_text(encoding="utf-8"))
    function = next(
        node
        for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == "pcb_coverage_report_lines"
    )
    owner_names = {
        "pcb_measurement_report_lines",
        "pcb_drc_rule_coverage_report_lines",
        "pcb_layout_report_lines",
        "pcb_thermal_via_report_lines",
        "pcb_component_inventory_report_lines",
    }
    owner_calls = sorted(
        (
            node.lineno,
            node.func.id,
        )
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in owner_names
    )

    assert tuple(name for _, name in owner_calls) == (
        "pcb_measurement_report_lines",
        "pcb_drc_rule_coverage_report_lines",
        "pcb_layout_report_lines",
        "pcb_thermal_via_report_lines",
        "pcb_component_inventory_report_lines",
    )
    calls = {
        node.func.id: node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in owner_names
    }

    def report_field(node: ast.expr) -> str:
        assert isinstance(node, ast.Attribute)
        assert isinstance(node.value, ast.Name) and node.value.id == "report"
        return node.attr

    assert {
        keyword.arg: report_field(keyword.value)
        for keyword in calls["pcb_measurement_report_lines"].keywords
    } == {
        "decoupling": "pcb_decoupling",
        "protection_path": "pcb_protection_path",
        "track_width": "pcb_track_width",
        "reference_plane": "pcb_reference_plane",
        "switching_loop": "pcb_switching_loop",
    }
    assert {
        keyword.arg: report_field(keyword.value)
        for keyword in calls["pcb_drc_rule_coverage_report_lines"].keywords
    } == {
        "pair_rules": "pcb_differential_pair_rules",
        "signal_paths": "pcb_signal_path_rules",
    }
    assert {
        keyword.arg: report_field(keyword.value)
        for keyword in calls["pcb_layout_report_lines"].keywords
    } == {
        "keepouts": "pcb_keepout_coverage",
        "rf_antennas": "pcb_rf_module_antenna_coverage",
        "touch_clearance": "pcb_touch_pad_clearance_coverage",
    }
    assert report_field(calls["pcb_thermal_via_report_lines"].args[0]) == (
        "pcb_thermal_via_coverage"
    )
    assert report_field(calls["pcb_component_inventory_report_lines"].args[0]) == (
        "pcb_component_inventory"
    )
    assert design_lint_pcb_report.pcb_coverage_report_lines.__module__ == (
        design_lint_pcb_report.__name__
    )


def test_pcb_report_section_arguments_name_their_coverage_records() -> None:
    section_renderers = (
        (
            design_lint_pcb_measurement_report.pcb_decoupling_report_lines,
            PcbDecouplingCoverageReport,
        ),
        (
            design_lint_pcb_measurement_report.pcb_protection_path_report_lines,
            PcbProtectionPathCoverageReport,
        ),
        (
            design_lint_pcb_measurement_report.pcb_track_width_report_lines,
            PcbTrackWidthCoverageReport,
        ),
        (
            design_lint_pcb_measurement_report.pcb_reference_plane_report_lines,
            PcbReferencePlaneCoverageReport,
        ),
        (
            design_lint_pcb_measurement_report.pcb_switching_loop_report_lines,
            PcbSwitchingLoopCoverageReport,
        ),
    )
    for renderer, coverage_type in section_renderers:
        assert get_type_hints(renderer) == {"coverage": coverage_type, "return": list[str]}

    assert get_type_hints(design_lint_pcb_measurement_report.pcb_measurement_report_lines) == {
        "decoupling": PcbDecouplingCoverageReport,
        "protection_path": PcbProtectionPathCoverageReport,
        "track_width": PcbTrackWidthCoverageReport,
        "reference_plane": PcbReferencePlaneCoverageReport,
        "switching_loop": PcbSwitchingLoopCoverageReport,
        "return": list[str],
    }
    assert get_type_hints(design_lint_pcb_layout_report.pcb_layout_report_lines) == {
        "keepouts": PcbKeepoutCoverageReport,
        "rf_antennas": PcbRfModuleAntennaCoverageReport,
        "touch_clearance": PcbTouchPadClearanceCoverageReport,
        "return": list[str],
    }
    assert get_type_hints(design_lint_pcb_drc_report.pcb_drc_rule_coverage_report_lines) == {
        "pair_rules": PcbDifferentialPairRuleCoverageReport,
        "signal_paths": PcbSignalPathRuleCoverageReport,
        "return": list[str],
    }
    assert get_type_hints(
        design_lint_pcb_component_inventory_report.pcb_component_inventory_report_lines
    ) == {
        "inventory": PcbComponentInventoryCoverageReport,
        "return": list[str],
    }


def test_pcb_report_owners_stay_within_the_review_threshold() -> None:
    modules = (
        "design_lint_pcb_report.py",
        "design_lint_pcb_drc_report.py",
        "design_lint_pcb_measurement_report.py",
        "design_lint_pcb_layout_report.py",
        "design_lint_pcb_component_inventory_report.py",
    )
    assert all(line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES for name in modules)
