"""A linked transient initial bound must cover steady-state heating."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_thermal_models import ComponentThermalBudget
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_transient_thermal import thermal

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def linked_requirement(initial):
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={
            "maximum_expected_power_w": 0.1,
            "thermal_budget": ComponentThermalBudget(
                maximum_ambient_c=40,
                maximum_component_c=80,
                thermal_resistance_c_per_w=100,
                thermal_model_basis="Synthetic steady model",
            ),
            "transient_thermal": thermal().model_copy(
                update={
                    "initial_thermal_reference": "steady-state",
                    "initial_component_temperature_c": initial,
                }
            ),
        }
    )
    return spec.model_copy(update={"requirements": (entry,)})


@pytest.mark.parametrize("initial,expected", [(50, "PASS"), (49.99, "FAIL")])
def test_initial_temperature_covers_steady(initial, expected):
    checks = component_power_rating_checks(linked_requirement(initial), netlist())
    row = next(c for c in checks if c.id.endswith("/transient-initial-temperature"))
    assert row.status == expected and row.observed == 50
    temperature = next(c for c in checks if c.id.endswith("/transient-thermal"))
    assert temperature.status == ("PASS" if expected == "PASS" else "NOT_APPLICABLE")


def test_initial_link_requires_steady_budget_and_native_identity():
    spec = linked_requirement(50)
    entry = spec.requirements[0]
    with pytest.raises(ValidationError, match="requires a thermal budget"):
        type(entry).model_validate({**entry.model_dump(), "thermal_budget": None})
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/transient-initial-temperature")).status
        == "NOT_APPLICABLE"
    )


def test_unlinked_initial_does_not_infer_a_reference():
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"transient_thermal": thermal()})
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert not any(c.id.endswith("/transient-initial-temperature") for c in checks)
