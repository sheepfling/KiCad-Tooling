"""Duplicate native pin numbers cannot establish a USB endpoint."""

import pytest

from kicad_tooling.hwrepo.usb_peer_endpoint_analysis import (
    pin_net_index,
    usb_endpoint,
    usb_endpoint_reference_pins,
)
from tests.usb_peer_reference_support import usb_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def test_duplicate_usb_pin_inventory_is_not_a_complete_endpoint():
    source = usb_peer_netlist()
    assert usb_endpoint_reference_pins(source, "U1")
    assert usb_endpoint("U1", source, connector=False, assignments=pin_net_index(source))
    changed = source.model_copy(
        update={
            "component_pin_numbers": {
                **source.component_pin_numbers,
                "U1": ("1", "2", "3", "3", "4"),
            }
        }
    )
    assert usb_endpoint_reference_pins(changed, "U1") is None
    assert not usb_endpoint("U1", changed, connector=False, assignments=pin_net_index(changed))
