"""Reversing passive terminals must reopen an exact bridge review."""

import pytest

from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_optional_component_topologies import (
    optional_component_topology_candidates,
    selected_component_topology_rules,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_capacitor_rail_bridges import capacitor_bridge_fixture
from tests.test_ferrite_ground_bridges import ground_bridge_fixture as ferrite_fixture
from tests.test_fuse_ground_bridges import ground_bridge_fixture as fuse_fixture
from tests.test_inductor_ground_bridges import ground_bridge_fixture as inductor_fixture
from tests.test_low_resistance_ground_bridges import fixture as low_ground_fixture
from tests.test_low_resistance_rail_bridges import fixture as low_rail_fixture
from tests.test_series_element_rail_bridges import series_bridge_fixture
from tests.test_zero_ohm_ground_bridges import ground_bridge_fixture as zero_ground_fixture
from tests.test_zero_ohm_rail_bridges import rail_bridge_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    "rule,source",
    [
        ("component.capacitor_rail_bridge", capacitor_bridge_fixture()),
        ("component.series_element_rail_bridge", series_bridge_fixture()),
        ("component.low_resistance_ground_bridge", low_ground_fixture("1R", "GND")),
        ("component.low_resistance_rail_bridge", low_rail_fixture("1R", "+5V")),
        ("component.inductor_ground_bridge", inductor_fixture()),
        ("component.ferrite_ground_bridge", ferrite_fixture()),
        ("component.fuse_ground_bridge", fuse_fixture()),
        ("component.zero_ohm_ground_bridge", zero_ground_fixture()),
        ("component.zero_ohm_rail_bridge", rail_bridge_fixture()),
    ],
)
def test_bridge_terminal_swap_reopens_review(
    rule: DesignLintRuleId, source: NetlistContract
) -> None:
    selected = selected_component_topology_rules((rule,))
    (original,) = optional_component_topology_candidates(source, selected)
    (ref,) = source.components
    first, second = source.nets
    swapped = source.model_copy(update={"nets": {first: (f"{ref}.2",), second: (f"{ref}.1",)}})
    (changed,) = optional_component_topology_candidates(swapped, selected)
    assert original.subject == changed.subject
    assert fingerprint(original) != fingerprint(changed)
