"""Duplicate native inventory cannot establish a serial reference domain."""

import pytest

from kicad_tooling.hwrepo.serial_peer_reference_domains import pin_index, reference_domain
from tests.serial_peer_reference_support import serial_reference_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("fault", ("duplicate-number", "duplicate-reference"))
def test_ambiguous_serial_pin_inventory_cannot_establish_domain(fault):
    source = serial_reference_netlist()
    assert reference_domain("U1", source, pin_index(source), frozenset())
    inventories = dict(source.component_pin_numbers)
    if fault == "duplicate-number":
        inventories["U1"] = (*inventories["U1"], inventories["U1"][0])
    else:
        inventories["u1"] = inventories["U1"]
    changed = source.model_copy(update={"component_pin_numbers": inventories})
    assert reference_domain("U1", changed, pin_index(changed), frozenset()) is None
