"""Synthetic ideal RC discharge-time controls."""

from math import log

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.electrical_report_models import ElectricalCheck
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def discharge_envelope(duration: float = 3) -> CapacitorDischargeTime:
    return CapacitorDischargeTime(
        maximum_effective_capacitance_f=0.001,
        maximum_discharge_resistance_ohm=1000,
        maximum_initial_voltage_v=10,
        target_voltage_v=1,
        allowable_duration_s=duration,
        capacitance_basis="Synthetic maximum capacitance",
        resistance_basis="Synthetic maximum discharge resistance",
        voltage_basis="Synthetic voltage thresholds",
        duration_basis="Synthetic time requirement",
    )


def discharge_check(
    envelope: CapacitorDischargeTime, *, fault: str | None = None
) -> ElectricalCheck:
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )
    return next(c for c in checks if c.id.endswith("/discharge-time"))


@pytest.mark.parametrize(("duration", "expected"), ((3, "PASS"), (2, "FAIL")))
def test_discharge_duration(duration: float, expected: str) -> None:
    check = discharge_check(discharge_envelope(duration))
    assert check.status == expected
    assert check.observed == pytest.approx(log(10))


def test_discharge_requires_identity_and_descending_voltage():
    assert discharge_check(discharge_envelope(), fault="wrong-part-id").status == "NOT_APPLICABLE"
    with pytest.raises(ValidationError, match="exceed target"):
        CapacitorDischargeTime.model_validate(
            {**discharge_envelope().model_dump(), "target_voltage_v": 10}
        )
