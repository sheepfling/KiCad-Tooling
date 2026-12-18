"""Explicit native opens cannot establish a digital peer connection."""

import pytest

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.digital_peer_voltage_analysis import pin_assignment_index
from tests.design_lint_fixtures import spi_peer_voltage_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def test_native_open_overrides_assigned_peer_pin():
    source = spi_peer_voltage_netlist()
    net, pins = "SPI_SCK", source.nets["SPI_SCK"]
    pin = pins[0]
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert net in pin_assignment_index(source).net_names_by_pin_key[pin.casefold()]
    assert pin.casefold() not in pin_assignment_index(opened).net_names_by_pin_key
    assert (
        pin_assignment_index(opened).net_names_by_pin_key[pins[1].casefold()]
        == (pin_assignment_index(source).net_names_by_pin_key[pins[1].casefold()])
    )
    rule = "bus.spi_peer_voltage_review"
    assert any(item.rule_id == rule for item in candidates(source))
    assert all(pin not in item.subject for item in candidates(opened) if item.rule_id == rule)
