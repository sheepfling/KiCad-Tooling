"""Synthetic pulse stress for a mapped RC charge resistor."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_stress_models import CapacitorChargeStress
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def charge_stress(power=1.44, energy=0.072):
    return CapacitorChargeStress(
        allowable_peak_power_w=power,
        allowable_pulse_energy_j=energy,
        power_basis="Synthetic pulse power allowance",
        energy_basis="Synthetic pulse energy allowance",
    )


@pytest.mark.parametrize(
    ("power", "energy", "expected"),
    [(1.44, 0.072, "PASS"), (1.439, 0.0719, "FAIL")],
)
def test_charge_stress_bounds(power, energy, expected):
    spec = requirement()
    charge = charge_envelope().model_copy(
        update={"resistor": charge_resistor(), "stress": charge_stress(power, energy)}
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), charge_path_netlist()
    )
    for name, observed in (("rc-charge-peak-power", 1.44), ("rc-charge-energy", 0.072)):
        check = next(c for c in checks if c.id.endswith("/" + name))
        assert check.status == expected
        assert check.observed == pytest.approx(observed)


def test_charge_stress_requires_path_evidence():
    spec = requirement()
    charge = charge_envelope().model_copy(
        update={"resistor": charge_resistor(), "stress": charge_stress()}
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    observed = charge_path_netlist().model_copy(update={"dnp_components": ("R1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in checks
        if "/rc-charge-" in c.id and c.id.endswith(("power", "energy"))
    )


def test_charge_stress_requires_mapped_resistor():
    data = charge_envelope().model_dump()
    with pytest.raises(ValidationError):
        type(charge_envelope()).model_validate({**data, "stress": charge_stress().model_dump()})


@pytest.mark.parametrize(("allowance", "expected"), [(0.036, "PASS"), (0.0359, "FAIL")])
def test_repeated_charge_power(allowance, expected):
    spec = requirement()
    stress = charge_stress().model_copy(
        update={
            "minimum_repetition_period_s": 2,
            "allowable_average_power_w": allowance,
            "repetition_basis": "Synthetic minimum period",
            "average_power_basis": "Synthetic average allowance",
        }
    )
    charge = charge_envelope().model_copy(update={"resistor": charge_resistor(), "stress": stress})
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), charge_path_netlist()
    )
    check = next(c for c in checks if c.id.endswith("/rc-charge-average-power"))
    assert check.status == expected
    assert check.observed == pytest.approx(0.036)


def test_repetition_requires_all_limits():
    stress = charge_stress()
    with pytest.raises(ValidationError):
        type(stress).model_validate({**stress.model_dump(), "minimum_repetition_period_s": 2})


@pytest.mark.parametrize(
    ("current", "voltage", "expected"), [(0.12, 12, "PASS"), (0.119, 11.9, "FAIL")]
)
def test_charge_peak_current_and_voltage(current: float, voltage: float, expected: str) -> None:
    spec = requirement()
    stress = charge_stress().model_copy(
        update={
            "allowable_peak_current_a": current,
            "current_basis": "Synthetic current rating",
            "allowable_peak_voltage_v": voltage,
            "voltage_basis": "Synthetic voltage rating",
        }
    )
    charge = charge_envelope().model_copy(update={"resistor": charge_resistor(), "stress": stress})
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), charge_path_netlist()
    )
    for name, observed in (("rc-charge-peak-current", 0.12), ("rc-charge-peak-voltage", 12)):
        check = next(item for item in checks if item.id.endswith("/" + name))
        assert check.status == expected
        assert check.observed == pytest.approx(observed)


@pytest.mark.parametrize(
    "field",
    ["allowable_peak_current_a", "current_basis", "allowable_peak_voltage_v", "voltage_basis"],
)
def test_charge_peak_limits_require_matching_basis(field: str) -> None:
    with pytest.raises(ValidationError):
        type(charge_stress()).model_validate(
            {
                **charge_stress().model_dump(),
                field: 1 if field.startswith("allowable") else "Synthetic basis",
            }
        )
