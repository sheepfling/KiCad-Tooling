"""Synthetic constant-current capacitor hold-up controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorHoldUpEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def hold_up(duration: float) -> CapacitorHoldUpEnvelope:
    return CapacitorHoldUpEnvelope(
        minimum_effective_capacitance_f=0.001,
        minimum_initial_voltage_v=10,
        minimum_final_voltage_v=8,
        maximum_load_current_a=0.1,
        required_duration_s=duration,
        capacitance_basis="Synthetic effective minimum",
        load_basis="Synthetic constant load",
        voltage_basis="Synthetic usable voltage window",
    )


@pytest.mark.parametrize(("duration", "status"), ((0.02, "PASS"), (0.0201, "FAIL")))
def test_hold_up_duration(duration, status):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": hold_up(duration)})
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    check = next(c for c in checks if c.id.endswith("/hold-up-duration"))
    assert check.status == status
    assert check.observed == pytest.approx(0.02)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-net"))
    assert next(c for c in checks if c.id.endswith("/hold-up-duration")).status == "NOT_APPLICABLE"


def test_hold_up_requires_descending_voltage_and_capacitor():
    with pytest.raises(ValidationError, match="initial voltage"):
        CapacitorHoldUpEnvelope.model_validate(
            {**hold_up(1).model_dump(), "minimum_final_voltage_v": 10}
        )
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="capacitor symbol"):
        type(entry).model_validate(
            {**entry.model_dump(), "expected_symbol": "Device:R", "hold_up_envelope": hold_up(1)}
        )


@pytest.mark.parametrize(("resistance", "expected"), ((0, "PASS"), (1, "FAIL"), (25, "FAIL")))
def test_hold_up_series_drop_reduces_usable_window(resistance, expected):
    spec = requirement()
    envelope = hold_up(0.02).model_copy(
        update={
            "maximum_series_resistance_ohm": resistance,
            "series_resistance_basis": "Synthetic worst-case ESR and wiring",
        }
    )
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(c for c in checks if c.id.endswith("/hold-up-duration"))
    assert check.status == expected
    assert check.observed is not None and check.observed >= 0


def test_series_resistance_requires_basis():
    with pytest.raises(ValidationError, match="value and basis"):
        CapacitorHoldUpEnvelope.model_validate(
            {**hold_up(1).model_dump(), "maximum_series_resistance_ohm": 1}
        )
