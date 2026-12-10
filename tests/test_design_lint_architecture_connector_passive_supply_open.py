"""Guard the ownership and focused selection of passive supply-open lint."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.architecture]

RULE_ID = "connector.footprint_passive_supply_open_outlier"
OWNER_NAME = "connector_footprint_passive_supply_open.py"
OWNER_FUNCTION = "footprint_passive_supply_open_outlier_candidates"
EXPECTED_CASES = (
    "tests/test_connector_footprint_passive_supply_open.py::test_open_passive_vcc_contact_is_reviewed_with_a_common_peer_anchor",
    "tests/test_connector_footprint_passive_supply_open.py::test_split_supply_and_ineligible_open_contacts_stay_quiet_for_this_rule",
    "tests/test_connector_footprint_passive_supply_open.py::test_open_passive_supply_finding_is_stable_under_mapping_order",
    "tests/test_connector_footprint_passive_supply_open.py::test_passive_supply_scope_requires_source_matched_connector_reviews",
    "tests/test_connector_footprint_passive_supply_open.py::test_open_passive_supply_obeys_review_block_off_and_exact_ignore_policy",
    "tests/test_connector_footprint_passive_supply_open_parity.py::test_passive_supply_open_review_matches_cli_and_mcp",
    "tests/test_connector_footprint_passive_supply_open_native.py::test_passive_supply_open_fixture_sources_match_reviewed_hashes",
    "tests/test_connector_footprint_passive_supply_open_native.py::test_native_passive_supply_open_fault_and_control_repeat",
)


def test_passive_supply_open_predicate_has_a_small_typed_owner() -> None:
    path = HWREPO / OWNER_NAME
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    rules = tuple(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert len(rules) == 1
    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert OWNER_FUNCTION in functions
    assert rules[0].implementation_owner.endswith(f"{OWNER_NAME}#{OWNER_FUNCTION}")
    assert rules[0].implementation_owner in rules[0].implementation_refs
    assert rules[0].theme == "connectors"


def test_passive_supply_open_rule_selector_collects_only_its_registered_cases() -> None:
    result = collect_rule_nodes((RULE_ID,))
    assert result.returncode == 0, result.stdout + result.stderr
    for case in EXPECTED_CASES:
        assert case in result.stdout
    assert "tests/test_power_paths.py::" not in result.stdout
