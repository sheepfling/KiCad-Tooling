"""Precharged capacitors can drive current back into a charge source."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from tests.test_capacitor_rc_charge import charge_checks, charge_envelope
from tests.test_capacitor_rc_charge_path import charge_resistor
from tests.test_capacitor_rc_charge_stress import charge_stress

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def reverse_envelope(**overrides):
    return CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "maximum_initial_voltage_v": 15,
            "initial_voltage_basis": "Synthetic precharge bound",
            "allowable_reverse_current_a": 0.05,
            "reverse_current_basis": "Synthetic source reverse-current limit",
            **overrides,
        }
    )


@pytest.mark.parametrize(
    ("initial", "status", "current"), ((10, "PASS", 0), (15, "PASS", 0.05), (16, "FAIL", 0.06))
)
def test_reverse_current_uses_maximum_precharge_and_minimum_source(initial, status, current):
    envelope = reverse_envelope(maximum_initial_voltage_v=initial)
    check = next(c for c in charge_checks(envelope) if c.id.endswith("/rc-charge-reverse-current"))
    assert check.status == status
    assert check.observed == pytest.approx(current)
    unavailable = next(
        c for c in charge_checks(envelope, fault="wrong-part-id") if c.id == check.id
    )
    assert unavailable.status == "NOT_APPLICABLE"


def test_reverse_current_requires_complete_reviewed_bounds():
    for overrides in (
        {"maximum_initial_voltage_v": None},
        {"initial_voltage_basis": None},
        {"reverse_current_basis": None},
        {"maximum_initial_voltage_v": -1},
    ):
        with pytest.raises(ValidationError):
            reverse_envelope(**overrides)


def test_reverse_precharge_increases_resistor_stress():
    from kicad_tooling.hwrepo.capacitor_rc_charge_stress import rc_charge_stress_checks
    from tests.test_component_voltage_ratings import requirement

    envelope = reverse_envelope(
        maximum_initial_voltage_v=30, resistor=charge_resistor(), stress=charge_stress()
    )
    entry = requirement().requirements[0].model_copy(update={"rc_charge": envelope})
    checks = rc_charge_stress_checks(entry, "synthetic", True)
    peak = next(c for c in checks if c.id.endswith("/rc-charge-peak-power"))
    assert peak.observed == pytest.approx(4)
    assert peak.status == "FAIL"
