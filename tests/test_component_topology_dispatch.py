"""Selection and identity of opt-in component topology screens."""

import pytest

from kicad_tooling.hwrepo.design_lint_optional_component_topologies import (
    optional_component_topology_candidates,
    selected_component_topology_rules,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.catalog_reachability_topologies import topology_cases

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize("rule,source", topology_cases())
def test_selected_screen_emits_only_its_own_rule(
    rule: DesignLintRuleId, source: NetlistContract
) -> None:
    assert not selected_component_topology_rules(("component.unknown",))
    selected = selected_component_topology_rules((rule, "component.unknown"))
    assert selected == frozenset((rule,))
    assert not optional_component_topology_candidates(source, frozenset())
    candidates = optional_component_topology_candidates(source, selected)
    assert candidates
    assert all(candidate.rule_id == rule for candidate in candidates)
