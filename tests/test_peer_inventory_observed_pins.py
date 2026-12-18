"""Peer inventories must cover all native pin evidence for each instance."""

import pytest

from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_assignments,
)
from kicad_tooling.hwrepo.connector_peer_pin_scan import scan_connector_part_id_peer_pins
from tests.component_peer_power_input_support import generic_peer_power_input_netlist
from tests.connector_part_id_peer_support import connector_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.component_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]


@pytest.mark.parametrize("source", ("assigned", "open", "function", "type"))
def test_component_inventory_rejects_unlisted_native_pin(source: str) -> None:
    observed = generic_peer_power_input_netlist()
    assert scan_component_peer_power_input_assignments(observed).outliers
    updates = {
        "assigned": {"nets": {**observed.nets, "EXTRA": ("U2.3",)}},
        "open": {"unconnected_nets": {"open": ("U2.3",)}},
        "function": {"pin_functions": {**observed.pin_functions, "U2.3": "3"}},
        "type": {"pin_electrical_types": {**observed.pin_electrical_types, "U2.3": "passive"}},
    }
    scan = scan_component_peer_power_input_assignments(observed.model_copy(update=updates[source]))
    assert not scan.outliers
    assert scan.incomplete_pin_inventory_group_count == 1


@pytest.mark.parametrize("source", ("assigned", "open", "function", "type"))
def test_connector_inventory_rejects_unlisted_native_pin(source: str) -> None:
    observed = connector_netlist()
    assert scan_connector_part_id_peer_pins(observed).eligible_peer_group_count == 1
    updates = {
        "assigned": {"nets": {**observed.nets, "EXTRA": ("J2.3",)}},
        "open": {"unconnected_nets": {"open": ("J2.3",)}},
        "function": {"pin_functions": {**observed.pin_functions, "J2.3": "3"}},
        "type": {"pin_electrical_types": {**observed.pin_electrical_types, "J2.3": "passive"}},
    }
    scan = scan_connector_part_id_peer_pins(observed.model_copy(update=updates[source]))
    assert not scan.pin_groups
    assert scan.incomplete_pin_inventory_group_count == 1
