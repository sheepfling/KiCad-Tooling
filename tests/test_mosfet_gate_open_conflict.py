"""Distinguish an open MOSFET gate from contradictory native evidence."""

import pytest

from tests.test_mosfet_gate_connectivity import findings, lint, mosfet_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_open_gate_still_requests_no_peer_review():
    assert len(findings(lint(mosfet_netlist()))) == 1


def test_conflicting_gate_assignment_does_not_support_review():
    observed = mosfet_netlist(gate_net_members=("U1.1",)).model_copy(
        update={"unconnected_nets": {"unconnected-test": ("Q1.2",)}}
    )
    assert not findings(lint(observed))
