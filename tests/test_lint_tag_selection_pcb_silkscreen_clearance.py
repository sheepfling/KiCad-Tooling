"""Keep the silkscreen clearance rule's native lane in prerelease tag selection."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)

RULE_ID = "pcb.silkscreen_clearance_minimum_underconfigured"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_PCB_SILKSCREEN_CLEARANCE_MINIMUM_FIXTURES"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.catalog_lint,
    pytest.mark.rule_gate_integrity,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_lint_tag_selects_silkscreen_clearance_minimum_native_fixture() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()

    assert RULE_ID in rule_ids
    assert NATIVE_FIXTURE in fixtures
    required_fixtures = required_by_rule[RULE_ID]
    assert NATIVE_FIXTURE in required_fixtures
    assert set(required_fixtures) <= fixtures
    native_fixture_lines = "".join(f"Native-Fixture: {item}\n" for item in required_fixtures)
    scope = parse_tag_message(
        f"Focused deterministic lint gate\n\nLint-Rule: {RULE_ID}\n{native_fixture_lines}",
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.area is None
    assert scope.rule_id == RULE_ID
    assert scope.pytest_markexpr == (
        f'design_lint and (design_lint_rule(rule_id="{RULE_ID}") or rule_gate_integrity)'
    )
    assert scope.native_fixtures == required_fixtures
