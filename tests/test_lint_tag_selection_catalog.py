"""Keep rule-scoped prerelease tags tied to native fixture declarations."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint]

_RULE_SCOPES = tuple(
    pytest.param(
        rule_id,
        marks=pytest.mark.design_lint_rule(rule_id=rule_id),
        id=rule_id,
    )
    for rule_id in sorted(active_design_lint_rule_ids())
)


@pytest.mark.parametrize("rule_id", _RULE_SCOPES)
def test_lint_tag_selects_rule_and_all_its_configured_native_fixtures(rule_id: str) -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()
    assert rule_id in rule_ids
    required_fixtures = required_by_rule[rule_id]
    assert set(required_fixtures) <= fixtures
    native_fixture_lines = "".join(f"Native-Fixture: {item}\n" for item in required_fixtures)

    scope = parse_tag_message(
        f"Focused deterministic lint gate\n\nLint-Rule: {rule_id}\n{native_fixture_lines}",
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.area is None
    assert scope.rule_id == rule_id
    assert scope.pytest_markexpr == f'design_lint and design_lint_rule(rule_id="{rule_id}")'
    assert scope.native_fixtures == required_fixtures
