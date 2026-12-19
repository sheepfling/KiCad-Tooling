"""Explicit native opens cannot establish a digital peer connection."""

import pytest

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.digital_peer_voltage_analysis import pin_assignment_index
from kicad_tooling.hwrepo.digital_peer_voltage_scan import scan_digital_peer_voltage_reviews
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


@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
def test_ambiguous_pin_metadata_cannot_establish_peer_link(field):
    source = spi_peer_voltage_netlist()
    mapping = getattr(source, field)
    ambiguous = source.model_copy(update={field: {**mapping, "u1.1": mapping["U1.1"]}})
    baseline = scan_digital_peer_voltage_reviews(source)
    scan = scan_digital_peer_voltage_reviews(ambiguous)
    assert any(link.output_pin == "U1.1" for review in baseline.reviews for link in review.links)
    assert all(
        link.output_pin.casefold() != "u1.1" for review in scan.reviews for link in review.links
    )


@pytest.mark.parametrize("fault", ("repeated", "no-connect", "missing-inventory"))
def test_unreliable_supply_cannot_establish_voltage_domain(fault: str) -> None:
    source = spi_peer_voltage_netlist()
    if fault == "repeated":
        updates = {"nets": {**source.nets, "+5V": ("U1.8", "U1.8")}}
    elif fault == "no-connect":
        updates = {"pin_electrical_types": {**source.pin_electrical_types, "U1.8": "no_connect"}}
    else:
        updates = {"component_pin_numbers": {"U2": source.component_pin_numbers["U2"]}}
    assert scan_digital_peer_voltage_reviews(source).reviews
    assert not scan_digital_peer_voltage_reviews(source.model_copy(update=updates)).reviews
