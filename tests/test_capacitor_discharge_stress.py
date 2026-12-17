"""Synthetic discharge resistor peak-power and energy controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_stress_models import CapacitorDischargeStress
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def discharge_stress(*, power=0.2, energy=0.05):
    return CapacitorDischargeStress(
        minimum_resistance_ohm=500,
        allowable_peak_power_w=power,
        allowable_pulse_energy_j=energy,
        resistance_basis="Synthetic minimum resistance",
        power_basis="Synthetic pulse power allowance",
        energy_basis="Synthetic pulse energy allowance",
    )


def stress_checks(stress, *, dnp=False):
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": stress,
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    observed = discharge_path_netlist()
    if dnp:
        observed = observed.model_copy(update={"dnp_components": ("R1",)})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


@pytest.mark.parametrize(
    ("power", "energy", "expected"),
    (
        (0.2, 0.05, ("PASS", "PASS")),
        (0.199, 0.049, ("FAIL", "FAIL")),
    ),
)
def test_discharge_stress_boundaries(power, energy, expected):
    checks = stress_checks(discharge_stress(power=power, energy=energy))
    actual = tuple(
        next(c for c in checks if c.id.endswith("/" + name)).status
        for name in ("discharge-peak-power", "discharge-energy")
    )
    assert actual == expected


def test_missing_path_suppresses_stress():
    checks = stress_checks(discharge_stress(), dnp=True)
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in checks
        if c.id.endswith(("/discharge-peak-power", "/discharge-energy"))
    )


def test_stress_requires_mapped_resistor_and_ordered_bounds():
    envelope = discharge_envelope()
    for change in (
        {"stress": discharge_stress()},
        {
            "resistor": discharge_resistor(),
            "stress": discharge_stress().model_copy(
                update={
                    "minimum_resistance_ohm": 1001,
                }
            ),
        },
    ):
        with pytest.raises(ValidationError):
            type(envelope).model_validate({**envelope.model_dump(), **change})
