"""Capacitor ripple thermal screening uses the complete band loss."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_spectrum_models import (
    CapacitorRippleBand,
    CapacitorRippleSpectrum,
)
from kicad_tooling.hwrepo.capacitor_ripple_thermal_models import CapacitorRippleThermal
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def thermal() -> CapacitorRippleThermal:
    return CapacitorRippleThermal(
        maximum_ambient_c=50,
        maximum_node_c=75,
        thermal_resistance_c_per_w=50,
        maximum_other_loss_w=0.125,
        node_basis="Synthetic capacitor core",
        thermal_basis="Synthetic mounted core-to-ambient model",
        other_loss_basis="Synthetic dielectric loss",
    )


def thermal_spec(node: float):
    spec = requirement()
    spectrum = CapacitorRippleSpectrum(
        bands=(
            CapacitorRippleBand(
                minimum_hz=100,
                maximum_hz=200,
                maximum_current_a_rms=1,
                maximum_esr_ohm=0.1,
                basis="Synthetic low band",
            ),
            CapacitorRippleBand(
                minimum_hz=1000,
                maximum_hz=2000,
                maximum_current_a_rms=2,
                maximum_esr_ohm=0.05,
                basis="Synthetic high band",
            ),
        ),
        allowable_loss_w=1,
        allowance_basis="Synthetic loss allowance",
        spectrum_basis="Synthetic orthogonal bands",
    ).model_copy(update={"thermal": thermal().model_copy(update={"maximum_node_c": node})})
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"] = spectrum.model_dump()
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(("node", "expected"), [(71.25, "PASS"), (71.24, "FAIL")])
def test_ripple_thermal_boundary(node: float, expected: str) -> None:
    checks = component_voltage_rating_checks(thermal_spec(node), netlist())
    check = next(c for c in checks if c.id.endswith("/ripple-spectrum-thermal"))
    assert check.status == expected
    assert check.observed == 71.25


def test_ripple_thermal_requires_native_identity_and_complete_loss_model() -> None:
    checks = component_voltage_rating_checks(thermal_spec(75), netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/ripple-spectrum-thermal")).status
        == "NOT_APPLICABLE"
    )
    with pytest.raises(ValidationError, match="requires band ESR"):
        CapacitorRippleSpectrum.model_validate(
            {
                "bands": (
                    {
                        "minimum_hz": 10,
                        "maximum_hz": 20,
                        "maximum_current_a_rms": 1,
                        "basis": "Synthetic",
                    },
                ),
                "allowable_total_current_a_rms": 2,
                "total_current_rating_basis": "Synthetic",
                "spectrum_basis": "Synthetic",
                "thermal": thermal().model_dump(),
            }
        )
