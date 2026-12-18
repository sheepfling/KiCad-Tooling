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
