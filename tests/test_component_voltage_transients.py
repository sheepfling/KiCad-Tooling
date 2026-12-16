"""Synthetic voltage-transient applicability and limit controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.component_voltage_transient_models import ComponentVoltageTransient
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def transient(**changes) -> ComponentVoltageTransient:
    return ComponentVoltageTransient.model_validate(
        {
            "maximum_voltage_v": 18.0,
            "duration_s": 0.01,
            "allowable_voltage_v": 18.0,
            "rated_duration_s": 0.01,
            "stress_basis": "Synthetic rectangular surge envelope",
            "rating_basis": "Synthetic rated single pulse at reviewed temperature",
            **changes,
        }
    )


@pytest.mark.parametrize(
    "changes,expected",
    (
        ({}, ("PASS", "PASS")),
        ({"maximum_voltage_v": 18.01}, ("PASS", "FAIL")),
        ({"duration_s": 0.011}, ("FAIL", "NOT_APPLICABLE")),
    ),
)
def test_transient_limits(changes, expected):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"voltage_transient": transient(**changes)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert tuple(c.status for c in checks if "/transient-" in c.id) == expected


def test_repetition_scope_and_identity_are_required():
    pulse = transient(
        repetition_period_s=0.1,
        rated_minimum_repetition_period_s=0.2,
        repetition_basis="Synthetic repetition bound",
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"voltage_transient": pulse})
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = {c.id.rsplit("/", 1)[-1]: c for c in component_voltage_rating_checks(spec, netlist())}
    assert checks["transient-repetition"].status == "FAIL"
    assert checks["transient-voltage"].status == "NOT_APPLICABLE"
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/transient-" in c.id)
    for changes in (
        {"repetition_period_s": 0.1},
        {
            "duration_s": 0.3,
            "repetition_period_s": 0.2,
            "repetition_basis": "Synthetic",
            "rated_minimum_repetition_period_s": 0.2,
        },
    ):
        with pytest.raises(ValidationError):
            transient(**changes)
