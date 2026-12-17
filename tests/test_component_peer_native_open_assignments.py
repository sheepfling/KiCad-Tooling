"""Peer comparisons honor explicit native open-pin evidence."""

import pytest

from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_assignments,
    scan_component_peer_power_input_open_assignments,
)
from tests.component_peer_power_input_support import (
    generic_peer_power_input_netlist,
    named_peer_power_input_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_open_generic_peer_cannot_establish_split_assignment() -> None:
    observed = generic_peer_power_input_netlist().model_copy(
        update={"unconnected_nets": {"open": ("u2.1",)}}
    )
    scan = scan_component_peer_power_input_assignments(observed)
    assert scan.outliers == ()
    assert scan.open_assignment_pin_group_count == 1


def test_native_open_named_peer_is_reported_as_partial_open() -> None:
    observed = named_peer_power_input_netlist(
        assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B")
    ).model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    scan = scan_component_peer_power_input_open_assignments(observed)
    assert len(scan.outliers) == 1
    assert scan.outliers[0].assignments == {"U1.1": ("SYNTHETIC_RAIL_A",), "U2.1": ()}
