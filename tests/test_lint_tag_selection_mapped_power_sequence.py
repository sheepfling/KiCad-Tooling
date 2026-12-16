"""Require the exact native power-sequence lane in focused rule tags."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import (
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    required_native_fixtures_by_rule,
)
from tests.power_sequence_support import RULE_ID

NATIVE_FIXTURE = "KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_mapped_power_sequence_tag_requires_its_native_fixture() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    rule_ids = active_design_lint_rule_ids()
    required_by_rule = required_native_fixtures_by_rule()

    assert RULE_ID in rule_ids
    assert NATIVE_FIXTURE in fixtures
    required_fixtures = required_by_rule[RULE_ID]
    assert NATIVE_FIXTURE in required_fixtures
    assert set(required_fixtures) <= fixtures

    declarations = "".join(f"Native-Fixture: {item}\n" for item in required_fixtures)
    scope = parse_tag_message(
        f"Focused mapped power-sequence gate\n\nLint-Rule: {RULE_ID}\n{declarations}",
        fixtures,
        rule_ids,
        required_by_rule,
    )

    assert scope.rule_id == RULE_ID
    assert scope.native_fixtures == required_fixtures
