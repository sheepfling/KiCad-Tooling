"""Conservative series-resistance bounds for constant-power hold-up."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def series_envelope(duration=0.0072, resistance=0.0):
    return constant_power(duration).model_copy(
        update={
            "maximum_series_resistance_ohm": resistance,
            "series_resistance_basis": "Synthetic worst-case series resistance",
        }
    )


def series_check(envelope, *, fault=None):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"constant_power_hold_up": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )
    return next(c for c in checks if c.id.endswith("/constant-power-series-hold-up"))


def test_zero_resistance_matches_ideal_boundary():
    check = series_check(series_envelope())
    assert check.status == "PASS"
    assert check.observed == pytest.approx(0.0072)
    assert series_check(series_envelope(0.00721)).status == "FAIL"


def test_series_loss_reduces_guaranteed_duration():
    check = series_check(series_envelope(0.0072, 0.1))
    # P=2/0.8, I_bound=P/8, internal cutoff=8+I_bound*0.1.
    power = Fraction(5, 2)
    current = power / 8
    expected = Fraction(1, 1000) * (100 - (8 + current / 10) ** 2) / (2 * (power + current**2 / 10))
    assert check.status == "FAIL"
    assert check.observed == pytest.approx(float(expected))
    assert series_check(series_envelope(0.006, 0.1)).status == "PASS"


@pytest.mark.parametrize("resistance", (7, 30))
def test_no_guaranteed_voltage_window_or_stable_operating_point(resistance):
    check = series_check(series_envelope(0.001, resistance))
    assert check.status == "FAIL"
    assert check.observed == 0


def test_requires_matching_identity_and_resistance_basis():
    assert series_check(series_envelope(), fault="wrong-part-id").status == "NOT_APPLICABLE"
    with pytest.raises(ValidationError, match="value and basis"):
        CapacitorConstantPowerHoldUp.model_validate(
            {
                **constant_power(1).model_dump(),
                "maximum_series_resistance_ohm": 1,
            }
        )
