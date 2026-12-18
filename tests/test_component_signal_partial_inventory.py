"""Assigned signal splits remain visible with an open or ambiguous peer."""

import pytest

from kicad_tooling.hwrepo.component_repeated_signal_pins import (
    component_repeated_signal_pin_unassigned,
    component_signal_pin_net_divergences,
)
from tests.design_lint_fixtures.repeated_signal_pin_functions import (
    repeated_signal_pin_split_assignments_with_open_member,
)

RULE_ID = "component.repeated_signal_pin_assignment_divergence"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("ambiguous", (False, True))
def test_unassigned_or_ambiguous_peer_does_not_mask_split(ambiguous):
    source = repeated_signal_pin_split_assignments_with_open_member()
    if ambiguous:
        source = source.model_copy(
            update={
                "unconnected_nets": {},
                "nets": {**source.nets, "C": ("U1.3",), "D": ("U1.3",)},
            }
        )
    candidates = component_signal_pin_net_divergences(source)
    assert len(candidates) == 1
    assert candidates[0].evidence["U1.1"] == ("SIGNAL_A",)
    assert candidates[0].evidence["U1.2"] == ("SIGNAL_B",)
    assert "U1.3" not in candidates[0].evidence
    assert bool(component_repeated_signal_pin_unassigned(source)) != ambiguous


def test_common_assigned_peers_with_open_member_do_not_report_divergence():
    source = repeated_signal_pin_split_assignments_with_open_member().model_copy(
        update={"nets": {"COMMON": ("U1.1", "U1.2")}}
    )
    assert component_signal_pin_net_divergences(source) == ()
    assert len(component_repeated_signal_pin_unassigned(source)) == 1
