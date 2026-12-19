"""Endurance service comparisons require voltage rating scope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_endurance_models import CapacitorEnduranceScope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_endurance import endurance_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def voltage_endurance_spec(limit: float):
    spec = endurance_spec()
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["endurance"].update(
        maximum_rated_voltage_v=limit, voltage_scope_basis="Synthetic endurance voltage"
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("limit", "scope", "service"), [(12, "PASS", "PASS"), (1, "FAIL", "NOT_APPLICABLE")]
)
def test_endurance_voltage_scope(limit: float, scope: str, service: str) -> None:
    checks = component_voltage_rating_checks(voltage_endurance_spec(limit), netlist())
    assert next(c for c in checks if c.id.endswith("/endurance-voltage-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/endurance-service-hours")).status == service


def test_endurance_voltage_requires_basis() -> None:
    spec = endurance_spec().requirements[0].ripple_spectrum
    assert spec is not None and spec.endurance is not None
    with pytest.raises(ValidationError, match="limit and basis"):
        CapacitorEnduranceScope.model_validate(
            {**spec.endurance.model_dump(), "maximum_rated_voltage_v": 10}
        )
