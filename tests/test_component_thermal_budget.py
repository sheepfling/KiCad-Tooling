"""Synthetic steady-state thermal budget fault and control cases."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_thermal_models import ComponentThermalBudget
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def thermal_spec(limit: float):
    spec = requirement()
    entry = spec.requirements[0].model_dump()
    entry["thermal_budget"] = {
        "maximum_ambient_c": 50,
        "maximum_component_c": limit,
        "thermal_resistance_c_per_w": 100,
        "thermal_model_basis": "Synthetic mounted steady-state thermal model",
    }
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("limit,status", ((60, "PASS"), (59.99, "FAIL")))
def test_thermal_limit_at_and_below_predicted_temperature(limit, status):
    checks = component_power_rating_checks(thermal_spec(limit), netlist())
    result = next(c for c in checks if c.id.endswith("/thermal-budget"))
    assert result.status == status
    assert result.observed == 60


def test_thermal_budget_requires_matching_part_and_valid_inputs():
    checks = component_power_rating_checks(thermal_spec(60), netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/thermal-budget")).status == "NOT_APPLICABLE"
    for changes in (
        {"thermal_resistance_c_per_w": 0},
        {"maximum_ambient_c": -300},
        {"maximum_component_c": float("inf")},
        {"thermal_model_basis": ""},
    ):
        values = thermal_spec(60).requirements[0].thermal_budget
        assert values is not None
        with pytest.raises(ValidationError):
            ComponentThermalBudget.model_validate({**values.model_dump(), **changes})
