"""Require native export fixtures for IC rail capacitor focused tags."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

IC_RAIL_RULES = (
    "power.ic_decoupling_below_project_minimum",
    "power.ic_rail_without_fitted_capacitor",
)
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_IC_RAIL_CAPACITOR_FIXTURES"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=IC_RAIL_RULES[0]),
    pytest.mark.design_lint_rule(rule_id=IC_RAIL_RULES[1]),
]


@pytest.mark.parametrize(
    "rule_id",
    IC_RAIL_RULES,
    ids=("project-minimum", "missing-fitted-capacitor"),
)
@pytest.mark.rule_gate_integrity
def test_ic_rail_rule_tag_requires_its_native_fixture(rule_id: str) -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()

    assert rule_id in rule_ids
    required_fixtures = required_by_rule[rule_id]
    assert NATIVE_FIXTURE in fixtures
    assert NATIVE_FIXTURE in required_fixtures
    assert set(required_fixtures) <= fixtures

    declarations = "".join(f"Native-Fixture: {item}\n" for item in required_fixtures)
    scope = parse_tag_message(
        f"Focused IC rail capacitor gate\n\nLint-Rule: {rule_id}\n{declarations}",
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.rule_id == rule_id
    assert scope.native_fixtures == required_fixtures
