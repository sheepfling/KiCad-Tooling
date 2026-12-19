"""Selection and identity of opt-in component topology screens."""

import pytest

from kicad_tooling.hwrepo.design_lint_optional_component_topologies import (
    optional_component_topology_candidates,
    selected_component_topology_rules,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.diode_rail_orientation import netlist as diode_fixture
from tests.test_antiparallel_diodes import antiparallel_fixture
from tests.test_capacitor_rail_bridges import capacitor_bridge_fixture
from tests.test_ferrite_ground_bridges import ground_bridge_fixture as ferrite_fixture
from tests.test_fuse_ground_bridges import ground_bridge_fixture as fuse_fixture
from tests.test_fuse_zero_ohm_bypass import bypass_fixture
from tests.test_inductor_ground_bridges import ground_bridge_fixture as inductor_fixture
from tests.test_low_resistance_ground_bridges import fixture as low_ground_fixture
from tests.test_low_resistance_rail_bridges import fixture as low_rail_fixture
from tests.test_opposed_polarized_capacitors import opposed_fixture
from tests.test_opposed_series_diodes import series_fixture
from tests.test_parallel_fuses import parallel_fuse_fixture
from tests.test_series_element_rail_bridges import series_bridge_fixture
from tests.test_zero_ohm_ground_bridges import ground_bridge_fixture as zero_ground_fixture
from tests.test_zero_ohm_rail_bridges import rail_bridge_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    "rule,source",
    [
        ("component.diode_forward_rail_bridge", diode_fixture(anode_net="+5V", cathode_net="GND")),
        ("component.capacitor_rail_bridge", capacitor_bridge_fixture()),
        ("component.series_element_rail_bridge", series_bridge_fixture()),
        ("component.low_resistance_ground_bridge", low_ground_fixture("1R", "GND")),
        ("component.low_resistance_rail_bridge", low_rail_fixture("1R", "+5V")),
        ("component.inductor_ground_bridge", inductor_fixture()),
        ("component.ferrite_ground_bridge", ferrite_fixture()),
        ("component.fuse_ground_bridge", fuse_fixture()),
        ("component.zero_ohm_ground_bridge", zero_ground_fixture()),
        ("component.zero_ohm_rail_bridge", rail_bridge_fixture()),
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
