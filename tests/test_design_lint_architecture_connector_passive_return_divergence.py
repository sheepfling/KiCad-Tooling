"""Guard ownership and selection for passive return peer divergence."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.architecture,
]

RULE_ID = "connector.footprint_passive_return_assignment_divergence"
OWNER_NAME = "connector_footprint_passive_return_divergence.py"
OWNER_FUNCTION = "evaluate_footprint_passive_return_assignment_divergence"
EXPECTED_CASES = (
    "tests/test_connector_footprint_passive_return_divergence.py::test_split_passive_return_is_reviewed_with_exact_peer_and_anchor_evidence",
    "tests/test_connector_footprint_passive_return_divergence.py::test_zero_volt_return_function_is_reviewed_on_unindexed_split_nets",
    "tests/test_connector_footprint_passive_return_divergence.py::test_passive_return_divergence_requires_a_passive_role_and_common_anchor",
    "tests/test_connector_footprint_passive_return_divergence.py::test_unanchored_split_return_keeps_the_existing_repeated_pin_review",
    "tests/test_connector_footprint_passive_return_divergence.py::test_passive_return_divergence_is_stable_under_mapping_order",
    "tests/test_connector_footprint_passive_return_divergence.py::test_passive_return_divergence_defaults_off_and_obeys_override_and_ignore",
    "tests/test_connector_footprint_passive_return_divergence_parity.py::test_passive_return_divergence_review_matches_cli_and_mcp",
    "tests/test_connector_footprint_passive_return_divergence_native.py::test_passive_return_fixture_sources_match_reviewed_hashes",
    "tests/test_connector_footprint_passive_return_divergence_native.py::test_native_passive_return_peer_divergence_cases_are_repeatable",
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_divergence_has_a_small_connector_theme_owner() -> None:
    path = HWREPO / OWNER_NAME
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    functions = {
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    rules = tuple(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert len(rules) == 1
    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert OWNER_FUNCTION in functions
    assert rules[0].implementation_owner.endswith(f"{OWNER_NAME}#{OWNER_FUNCTION}")
    assert rules[0].implementation_owner in rules[0].implementation_refs
    assert rules[0].theme == "connectors"
    assert rules[0].default_mode == "off"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_divergence_rule_selects_its_fault_and_control_cases() -> None:
    result = collect_rule_nodes((RULE_ID,))

    assert result.returncode == 0, result.stdout + result.stderr
    for case in EXPECTED_CASES:
        assert case in result.stdout
    assert "tests/test_connector_footprint_passive_supply_divergence.py::" not in result.stdout
