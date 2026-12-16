"""Keep regulator-passive project-gate tests available to focused selectors."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.test_regulator_required_passives import RULE_ID

GATE_PATH = "tests/test_verify_regulator_required_passives.py"
DIRECT_PATH = "tests/test_regulator_required_passives.py"
NATIVE_PATH = "tests/test_regulator_required_passives_native_fixture.py"
TAG_PATH = "tests/test_lint_tag_selection_regulator_required_passives.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_selector_collects_project_gate_faults_controls_and_native_fixture() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(GATE_PATH, DIRECT_PATH, NATIVE_PATH, TAG_PATH),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_mapped_regulator_passive_fault_reaches_project_gates[verify]",
        f"{GATE_PATH}::test_project_policy_controls_regulator_passive_finding[exact-ignore-check_all]",
        f"{GATE_PATH}::test_exact_and_authored_alternative_topologies_remain_quiet[exact-required-topology-check_all]",
        f"{GATE_PATH}::test_unconfigured_topology_does_not_infer_requirements_from_values[verify]",
        f"{NATIVE_PATH}::test_native_regulator_passive_topology_faults_and_control_are_source_bound",
        f"{TAG_PATH}::test_regulator_passive_tag_requires_its_native_fixture",
    ):
        assert expected_node in result.stdout
