"""Keep the generic connector power-input rule's native lane in focused tags."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

RULE_ID = "connector.unconnected_power_input"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_CONNECTOR_FIXTURES"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.rule_gate_integrity,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_lint_tag_selects_generic_connector_power_input_native_fixture() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()

    assert RULE_ID in rule_ids
    assert NATIVE_FIXTURE in fixtures
    required_fixtures = required_by_rule[RULE_ID]
    assert required_fixtures == (NATIVE_FIXTURE,)
    scope = parse_tag_message(
        f"Focused connector power-input gate\n\nLint-Rule: {RULE_ID}\n"
        + "".join(f"Native-Fixture: {fixture}\n" for fixture in required_fixtures),
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.rule_id == RULE_ID
    assert scope.pytest_markexpr == (
        f'design_lint and (design_lint_rule(rule_id="{RULE_ID}") or rule_gate_integrity)'
    )
    assert scope.native_fixtures == required_fixtures
