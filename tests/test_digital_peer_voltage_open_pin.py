"""Native open evidence invalidates an authored digital voltage link."""

import pytest

from kicad_tooling.hwrepo.digital_peer_voltages import digital_peer_voltage_checks
from tests.test_digital_peer_voltages import observed, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("pin", ("U1.12", "U2.3"))
def test_open_peer_cannot_pass_voltage_check(pin):
    source = observed()
    baseline = digital_peer_voltage_checks(requirement(), source)
    assert baseline[-1].status == "PASS"
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    checks = digital_peer_voltage_checks(requirement(), opened)
    assert any(item.status == "FAIL" and pin in item.detail for item in checks)
    assert checks[-1].status == "NOT_APPLICABLE"


@pytest.mark.parametrize("fault", ("repeated", "no-connect", "missing-inventory", "symbol"))
def test_unreliable_native_peer_cannot_pass_voltage_check(fault: str) -> None:
    source = observed()
    if fault == "repeated":
        updates = {"nets": {"SPI_MOSI": ("U1.12", "U2.3", "U2.3")}}
    elif fault == "no-connect":
        updates = {"pin_electrical_types": {"U2.3": "no_connect"}}
    elif fault == "missing-inventory":
        updates = {"component_pin_numbers": {"U1": ("12",)}}
    else:
        updates = {"component_symbols": {**source.component_symbols, "u2": "Synthetic:Other"}}
    checks = digital_peer_voltage_checks(requirement(), source.model_copy(update=updates))
    assert any(item.status == "FAIL" for item in checks)
    assert checks[-1].status == "NOT_APPLICABLE"
