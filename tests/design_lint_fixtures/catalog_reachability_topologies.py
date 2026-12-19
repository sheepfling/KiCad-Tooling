"""Synthetic faults for opt-in component topology catalog screens."""

from kicad_tooling.hwrepo.design_lint_isolated_passive import isolated_passive_candidates
from kicad_tooling.hwrepo.design_lint_open_passive import open_passive_candidates
from kicad_tooling.hwrepo.design_lint_optional_component_topologies import (
    optional_component_topology_candidates,
    selected_component_topology_rules,
)
from kicad_tooling.hwrepo.design_lint_passive_islands import passive_island_candidates
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.diode_rail_orientation import netlist as diode_fixture
from tests.test_antiparallel_diodes import antiparallel_fixture
from tests.test_capacitor_rail_bridges import capacitor_bridge_fixture
from tests.test_ferrite_ground_bridges import ground_bridge_fixture as ferrite_fixture
from tests.test_fuse_diode_bypass import fuse_diode_fixture
from tests.test_fuse_ground_bridges import ground_bridge_fixture as fuse_fixture
from tests.test_fuse_zero_ohm_bypass import bypass_fixture
from tests.test_inductor_ground_bridges import ground_bridge_fixture as inductor_fixture
from tests.test_low_resistance_ground_bridges import fixture as low_ground_fixture
from tests.test_low_resistance_rail_bridges import fixture as low_rail_fixture
from tests.test_opposed_polarized_capacitors import opposed_fixture
from tests.test_opposed_series_diodes import series_fixture
from tests.test_parallel_fuses import parallel_fuse_fixture
from tests.test_series_element_rail_bridges import series_bridge_fixture
from tests.test_two_pin_passive_island import island_fixture
from tests.test_two_pin_passive_open import passive_open_netlist
from tests.test_zero_ohm_ground_bridges import ground_bridge_fixture as zero_ground_fixture
from tests.test_zero_ohm_rail_bridges import rail_bridge_fixture


def topology_cases() -> tuple[tuple[DesignLintRuleId, NetlistContract], ...]:
    """Build independent synthetic faults for each topology screen."""
    return (
        (
            "component.diode_forward_rail_bridge",
            diode_fixture(anode_net="+5V", cathode_net="GND"),
        ),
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
    )


def topology_rule_ids() -> set[str]:
    """Run configured screens against synthetic faults."""
    cases = topology_cases()
    selected = selected_component_topology_rules(
        (*(rule for rule, _ in cases), "component.fuse_diode_bypass")
    )
    reached = {
        item.rule_id
        for source in (
            *(source for _, source in cases),
            fuse_diode_fixture(),
            passive_open_netlist(),
            passive_open_netlist().model_copy(update={"nets": {}}),
            island_fixture(),
        )
        for item in optional_component_topology_candidates(source, selected)
    }
    reached.update(item.rule_id for item in open_passive_candidates(passive_open_netlist()))
    reached.update(
        item.rule_id
        for item in isolated_passive_candidates(
            passive_open_netlist().model_copy(update={"nets": {}})
        )
    )
    reached.update(item.rule_id for item in passive_island_candidates(island_fixture()))
    return reached
