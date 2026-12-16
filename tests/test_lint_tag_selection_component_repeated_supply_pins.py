"""Tie the repeated supply-pin gate tag to its exact native fixture lane."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

RULE_ID = "component.repeated_supply_pin_function"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_COMPONENT_REPEATED_SUPPLY_PIN_FIXTURES"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_lint_tag_selects_repeated_supply_pin_rule_and_native_fixture() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()

    assert RULE_ID in rule_ids
    assert NATIVE_FIXTURE in fixtures
    assert required_by_rule[RULE_ID] == (NATIVE_FIXTURE,)
    scope = parse_tag_message(
        "Focused deterministic lint gate\n\n"
        f"Lint-Rule: {RULE_ID}\n"
        f"Native-Fixture: {NATIVE_FIXTURE}\n",
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.area is None
    assert scope.rule_id == RULE_ID
    assert scope.pytest_markexpr == (
        f'design_lint and (design_lint_rule(rule_id="{RULE_ID}") or rule_gate_integrity)'
    )
    assert scope.native_fixtures == (NATIVE_FIXTURE,)
