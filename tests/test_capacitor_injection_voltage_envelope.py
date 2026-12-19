"""Persistent discharge injection must fit the capacitor voltage envelope."""

import pytest

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("current", "expected"), [(0.01, "PASS"), (0.012, "PASS"), (0.013, "FAIL")]
)
def test_injection_equilibrium_fits_voltage(current: float, expected: str) -> None:
    envelope = CapacitorDischargeTime.model_validate(
        {
            **discharge_envelope().model_dump(),
            "injection": {"maximum_current_a": current, "basis": "Synthetic injection"},
        }
    )
    spec = requirement(maximum_expected_voltage_v=12)
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    spec = spec.model_copy(update={"requirements": (entry,)})
    for observed, status in (
        (netlist(), expected),
        (netlist(fault="wrong-part-id"), "NOT_APPLICABLE"),
    ):
        checks = component_voltage_rating_checks(spec, observed)
        check = next(c for c in checks if c.id.endswith("/discharge-injection-voltage-envelope"))
        assert check.status == status
        if status != "NOT_APPLICABLE":
            assert check.observed == pytest.approx(current * 1000)
