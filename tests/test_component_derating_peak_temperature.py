"""A derating curve must cover the applicable transient component peak."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_transient_thermal_models import ComponentPeriodicThermal
from tests.test_component_power_derating import curve
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_repetition import repetition_spec
from tests.test_component_thermal_budget import thermal_spec
from tests.test_component_transient_thermal import thermal

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def peak_spec(temperature: float):
    spec = thermal_spec(100)
    entry = spec.requirements[0].model_copy(
        update={
            "power_derating": curve(temperature).model_copy(
                update={"thermal_reference": "component-peak"}
            ),
        }
    )
    return spec.model_copy(update={"requirements": (entry,)})


@pytest.mark.parametrize(("temperature", "expected"), [(70, "PASS"), (69.99, "FAIL")])
def test_derating_covers_transient_peak(temperature: float, expected: str) -> None:
    spec = peak_spec(temperature)
    assert spec.requirements[0].power_derating is not None
    entry = spec.requirements[0].model_copy(
        update={
            "power_derating": spec.requirements[0].power_derating.model_copy(
                update={"thermal_reference": "component-peak"}
            ),
            "transient_thermal": thermal(),
        }
    )
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(c for c in checks if c.id.endswith("/derating-thermal-reference"))
    assert check.status == expected and check.observed == 70


def test_peak_reference_requires_applicable_impedance() -> None:
    spec = peak_spec(70)
    entry = spec.requirements[0]
    assert entry.power_derating is not None
    data = entry.model_dump()
    data["power_derating"]["thermal_reference"] = "component-peak"
    with pytest.raises(ValidationError, match="requires transient thermal"):
        type(entry).model_validate(data)
    data["transient_thermal"] = thermal().model_copy(update={"impedance_valid_duration_s": 0.009})
    entry = type(entry).model_validate(data)
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert (
        next(c for c in checks if c.id.endswith("/derating-thermal-reference")).status
        == "NOT_APPLICABLE"
    )


def test_periodic_peak_uses_periodic_impedance() -> None:
    spec = peak_spec(80)
    entry = spec.requirements[0]
    assert entry.power_derating is not None
    periodic = ComponentPeriodicThermal(
        minimum_valid_period_s=0.02,
        maximum_valid_duration_s=0.01,
        maximum_peak_impedance_c_per_w=15,
        basis="Synthetic periodic bound",
    )
    entry = entry.model_copy(
        update={
            "power_derating": entry.power_derating.model_copy(
                update={"thermal_reference": "component-peak"}
            ),
            "transient_thermal": thermal().model_copy(update={"periodic": periodic}),
        }
    )
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert (
        next(c for c in checks if c.id.endswith("/derating-thermal-reference")).status
        == "NOT_APPLICABLE"
    )

    repeated = repetition_spec(0.02)
    repeated_entry = repeated.requirements[0].model_copy(
        update={
            "power_derating": entry.power_derating,
            "transient_thermal": entry.transient_thermal,
        }
    )
    checks = component_power_rating_checks(
        repeated.model_copy(update={"requirements": (repeated_entry,)}), netlist()
    )
    result = next(c for c in checks if c.id.endswith("/derating-thermal-reference"))
    assert result.status == "PASS" and result.observed == 80
