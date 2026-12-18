"""Reviewed resistor peak voltage and RMS dissipation boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_resistor_voltage_models import ComponentResistorVoltage
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def voltage() -> ComponentResistorVoltage:
    return ComponentResistorVoltage(
        maximum_rms_voltage_v=1,
        maximum_peak_voltage_v=2,
        minimum_resistance_ohm=10,
        allowable_peak_working_voltage_v=2,
        voltage_basis="Synthetic waveform bounds",
        resistance_basis="Synthetic minimum resistance",
        rating_basis="Synthetic peak rating",
    )


@pytest.mark.parametrize(
    "peak_limit,power,expected", ((2, 0.1, ("PASS", "PASS")), (1.99, 0.099, ("FAIL", "FAIL")))
)
def test_resistor_voltage_bounds(
    peak_limit: float, power: float, expected: tuple[str, str]
) -> None:
    spec = requirement(maximum_expected_power_w=power)
    entry = spec.requirements[0].model_copy(
        update={
            "resistor_voltage": voltage().model_copy(
                update={"allowable_peak_working_voltage_v": peak_limit}
            )
        }
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_power_rating_checks(spec, netlist())
    assert (
        tuple(
            c.status
            for c in checks
            if c.id.endswith(("/resistor-working-voltage", "/resistor-voltage-power"))
        )
        == expected
    )
    unmatched = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in unmatched if c.id.endswith("/resistor-voltage-power")).status
        == "NOT_APPLICABLE"
    )


def test_reject_inconsistent_voltage_bounds() -> None:
    with pytest.raises(ValidationError, match="Peak voltage"):
        ComponentResistorVoltage.model_validate(
            {**voltage().model_dump(), "maximum_peak_voltage_v": 0.5}
        )
