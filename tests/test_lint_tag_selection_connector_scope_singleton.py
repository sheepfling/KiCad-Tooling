"""Verify connector scope singleton tag scope and native lane."""

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

RULE_ID = "connector.return_supply_scope_singleton"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_MIXED_INTERFACE_RETURN_FIXTURES"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.catalog_lint,
    pytest.mark.rule_gate_integrity,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_lint_tag_selects_scope_singleton_native_fixture() -> None:
    fixtures = configured_native_fixtures(Path(__file__).resolve().parents[1])
    rules = active_design_lint_rule_ids()
    required = required_native_fixtures_by_rule()
    assert RULE_ID in rules
    assert NATIVE_FIXTURE in fixtures
    assert required[RULE_ID] == (NATIVE_FIXTURE,)
    scope = parse_tag_message(
        f"Connector scope singleton gate\n\nLint-Rule: {RULE_ID}\nNative-Fixture: {NATIVE_FIXTURE}\n",
        fixtures,
        rules,
        required,
    )
    assert scope.rule_id == RULE_ID
    assert scope.pytest_markexpr == (
        f'design_lint and (design_lint_rule(rule_id="{RULE_ID}") or rule_gate_integrity)'
    )
    assert scope.native_fixtures == (NATIVE_FIXTURE,)
