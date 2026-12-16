"""Linear capacitor startup current budget controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorChargingEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def charging(allowance: float) -> CapacitorChargingEnvelope:
    return CapacitorChargingEnvelope(
        maximum_capacitance_f=0.001,
        voltage_change_v=10,
        minimum_ramp_s=0.1,
        concurrent_load_a=0.2,
        allowable_source_current_a=allowance,
        capacitance_basis="Synthetic maximum capacitance",
        ramp_basis="Synthetic linear ramp",
        source_current_basis="Synthetic source and concurrent load budget",
    )


@pytest.mark.parametrize(("allowance", "status"), ((0.3, "PASS"), (0.299, "FAIL")))
def test_linear_charging_current(allowance, status):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"charging_envelope": charging(allowance)})
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    check = next(c for c in checks if c.id.endswith("/charging-current"))
    assert check.status == status
    assert check.observed == pytest.approx(0.3)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/charging-current")).status == "NOT_APPLICABLE"


def test_charging_requires_capacitor_identity_and_positive_ramp():
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="capacitor symbol"):
        type(entry).model_validate(
            {**entry.model_dump(), "expected_symbol": "Device:R", "charging_envelope": charging(1)}
        )
    with pytest.raises(ValidationError):
        CapacitorChargingEnvelope.model_validate({**charging(1).model_dump(), "minimum_ramp_s": 0})
