"""Keep IC rail capacitor project and native checks rule-selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "power.ic_rail_without_fitted_capacitor"
GATE_PATH = "tests/test_verify_ic_rail_without_fitted_capacitor.py"
NATIVE_PATH = "tests/test_ic_rail_capacitor_native_fixture_lane.py"
TAG_PATH = "tests/test_lint_tag_selection_ic_rail_capacitors.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_project_gate_controls_and_native_versions() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(GATE_PATH, NATIVE_PATH, TAG_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_project_gate_reviews_ic_rail_without_fitted_capacitor[verify]",
        (
            f"{GATE_PATH}::test_fitted_population_and_return_controls_reach_project_gates["
            "fitted-cap-verify]"
        ),
        (
            f"{GATE_PATH}::test_project_policy_controls_ic_rail_capacitor_review["
            "exact-ignore-check_all]"
        ),
        f"{NATIVE_PATH}::test_missing_capacitor_and_controls_export_repeatably[controller-10.0.0]",
        (
            f"{NATIVE_PATH}::test_missing_capacitor_and_controls_export_repeatably["
            "raspberry-pi-status-led-10.0.5]"
        ),
        f"{TAG_PATH}::test_ic_rail_rule_tag_requires_its_native_fixture[missing-fitted-capacitor]",
    ):
        assert expected_node in result.stdout
