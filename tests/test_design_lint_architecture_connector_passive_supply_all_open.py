"""Guard owner boundaries and focused selection for passive supply all-open lint."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]

RULE_ID = "connector.footprint_passive_supply_all_open"
OWNER_NAME = "connector_footprint_passive_supply_all_open.py"
OWNER_FUNCTION = "evaluate_footprint_passive_supply_all_open"
EXPECTED_CASES = (
    "tests/test_connector_footprint_passive_supply_all_open.py::test_all_open_passive_vcc_contacts_are_reviewed_when_enabled",
    "tests/test_connector_footprint_passive_supply_all_open.py::test_assigned_or_unanchored_passive_supply_contacts_stay_quiet",
    "tests/test_connector_footprint_passive_supply_all_open.py::test_passive_supply_all_open_is_stable_under_mapping_order",
    "tests/test_connector_footprint_passive_supply_all_open.py::test_passive_supply_all_open_obeys_block_off_and_exact_ignore_policy",
    "tests/test_connector_footprint_passive_supply_all_open_parity.py::test_passive_supply_all_open_review_matches_cli_and_mcp",
    "tests/test_connector_footprint_passive_supply_all_open_native.py::test_passive_supply_all_open_fixture_sources_match_reviewed_hashes",
    "tests/test_connector_footprint_passive_supply_all_open_native.py::test_native_passive_supply_all_open_fault_and_control_repeat",
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_all_open_predicate_has_a_small_theme_owner() -> None:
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


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_all_open_rule_selects_its_fault_and_control_cases() -> None:
    result = collect_rule_nodes((RULE_ID,))

    assert result.returncode == 0, result.stdout + result.stderr
    for case in EXPECTED_CASES:
        assert case in result.stdout
    assert "tests/test_power_paths.py::" not in result.stdout
