"""Select synthetic reachability coverage by exact active rule ID."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_fixtures.catalog_active_rule_reachability import (
    reachable_active_rule_ids,
)

pytestmark = pytest.mark.design_lint

ACTIVE_RULES = tuple(item for item in rule_catalog().rules if item.status == "active")
REACHABILITY_CASES = tuple(
    pytest.param(
        item.rule_id,
        id=item.rule_id,
        marks=pytest.mark.design_lint_rule(rule_id=item.rule_id),
    )
    for item in ACTIVE_RULES
)


@pytest.fixture(scope="module")
def active_rule_reachability() -> frozenset[str]:
    reached = frozenset(reachable_active_rule_ids())
    active = {item.rule_id for item in ACTIVE_RULES}
    assert reached == active
    return reached


@pytest.mark.rule_gate_integrity
@pytest.mark.parametrize("rule_id", REACHABILITY_CASES)
def test_every_active_rule_is_reachable_from_synthetic_cases(
    rule_id: str, active_rule_reachability: frozenset[str]
) -> None:
    assert rule_id in active_rule_reachability
