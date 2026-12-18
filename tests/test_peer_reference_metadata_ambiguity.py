"""Conflicting native pin metadata cannot establish a return domain."""

import pytest

from kicad_tooling.hwrepo.serial_peer_reference_review import unmapped_serial_peer_reference_reviews
from kicad_tooling.hwrepo.usb_peer_reference_review import usb_peer_reference_reviews
from tests.serial_peer_reference_support import serial_reference_netlist
from tests.usb_peer_reference_support import usb_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("interface", ("serial", "usb"))
@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
def test_conflicting_reference_metadata_does_not_establish_domain(interface, field):
    source = serial_reference_netlist() if interface == "serial" else usb_peer_netlist()
    scan = (
        unmapped_serial_peer_reference_reviews
        if interface == "serial"
        else usb_peer_reference_reviews
    )
    assert scan(source)
    mapping = getattr(source, field)
    pin = "U1.9" if interface == "serial" else "U1.3"
    changed = source.model_copy(update={field: {**mapping, pin.lower(): mapping[pin]}})
    assert not scan(changed)
