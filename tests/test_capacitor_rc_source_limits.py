"""Check ideal RC source delivery bounds and native evidence gating."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_source_limits import CapacitorChargeSourceLimits
from tests.test_capacitor_rc_charge import charge_checks, charge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("factor,expected", ((1, "PASS"), (0.99, "FAIL")))
def test_source_delivery_limits(factor, expected):
    limits = CapacitorChargeSourceLimits(
        maximum_delivered_charge_c=0.012 * factor,
        charge_basis="Synthetic charge limit",
        maximum_delivered_energy_j=0.144 * factor,
        energy_basis="Synthetic energy limit",
        maximum_peak_power_w=1.44 * factor,
        power_basis="Synthetic peak limit",
    )
    charge = charge_envelope().model_copy(update={"source_limits": limits})
    checks = charge_checks(charge)
    for name, value in (("charge", 0.012), ("energy", 0.144), ("power", 1.44)):
        check = next(c for c in checks if c.id.endswith(f"/rc-source-delivery-{name}"))
        assert check.status == expected and check.observed == pytest.approx(value)
    checks = charge_checks(charge, fault="wrong-part-id")
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/rc-source-delivery-" in c.id)


def test_source_limits_require_basis():
    with pytest.raises(ValidationError, match="matching reviewed bases"):
        CapacitorChargeSourceLimits(maximum_delivered_charge_c=1)
    with pytest.raises(ValidationError, match="matching reviewed bases"):
        CapacitorChargeSourceLimits()
