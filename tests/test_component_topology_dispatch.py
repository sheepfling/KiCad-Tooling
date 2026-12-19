"""Selection and identity of opt-in component topology screens."""

import pytest

from kicad_tooling.hwrepo.design_lint_optional_component_topologies import (
    optional_component_topology_candidates,
    selected_component_topology_rules,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_antiparallel_diodes import antiparallel_fixture
from tests.test_fuse_zero_ohm_bypass import bypass_fixture
from tests.test_opposed_polarized_capacitors import opposed_fixture
from tests.test_opposed_series_diodes import series_fixture
from tests.test_parallel_fuses import parallel_fuse_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    "rule,source",
    [
        ("component.opposed_series_diodes", series_fixture()),
        ("component.antiparallel_diodes", antiparallel_fixture()),
        ("component.opposed_polarized_capacitors", opposed_fixture()),
        ("component.parallel_fuses", parallel_fuse_fixture()),
        ("component.fuse_low_resistance_bypass", bypass_fixture(value="1R")),
        ("component.fuse_zero_ohm_bypass", bypass_fixture()),
    ],
)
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
