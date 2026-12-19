"""Peak bleed resistor stress with persistent injection."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def injected_envelope(current: float) -> CapacitorDischargeTime:
    return CapacitorDischargeTime.model_validate(
        {
            **discharge_envelope().model_dump(),
            "resistor": discharge_resistor(),
            "injection": {"maximum_current_a": current, "basis": "Synthetic injection"},
            "injected_stress": {
                "minimum_resistance_ohm": 500,
                "resistance_basis": "Synthetic resistance",
                "maximum_peak_power_w": 0.2,
                "power_basis": "Synthetic power",
                "maximum_peak_current_a": 0.02,
                "current_basis": "Synthetic current",
                "maximum_peak_voltage_v": 10,
                "voltage_basis": "Synthetic voltage",
            },
        }
    )


def injected_rows(envelope: CapacitorDischargeTime, *, dnp: bool = False):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    observed = discharge_path_netlist()
    if dnp:
        observed = observed.model_copy(update={"dnp_components": ("R1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    return {c.id.rsplit("/", 1)[-1]: c for c in checks if "/discharge-injected-" in c.id}


@pytest.mark.parametrize(
    ("current", "power", "voltage", "peak_current"),
    [
        (0.001, 0.2, 10, 0.02),
        (0.03, 0.9, 30, 0.03),
    ],
)
def test_injected_stress_includes_equilibrium(
    current: float, power: float, voltage: float, peak_current: float
):
    rows = injected_rows(injected_envelope(current))
    assert rows["discharge-injected-peak-power"].observed == pytest.approx(power)
    assert rows["discharge-injected-peak-voltage"].observed == pytest.approx(voltage)
    assert rows["discharge-injected-peak-current"].observed == pytest.approx(peak_current)
    assert all(row.status == ("PASS" if current == 0.001 else "FAIL") for row in rows.values())


def test_injected_stress_requires_native_resistor():
    assert all(
        row.status == "NOT_APPLICABLE"
        for row in injected_rows(injected_envelope(0.001), dnp=True).values()
    )


@pytest.mark.parametrize("missing", ["injection", "resistor"])
def test_injected_stress_requires_scoped_evidence(missing: str):
    data = injected_envelope(0.001).model_dump()
    with pytest.raises(ValidationError):
        CapacitorDischargeTime.model_validate({**data, missing: None})
