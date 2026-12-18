"""Reviewed ripple frequencies must be represented by the spectrum."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_spectrum_models import CapacitorRippleSpectrum
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_spectrum import _spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def frequency_spec(frequencies):
    spec = _spec(0.375)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"].update(
        {
            "required_frequency_hz": frequencies,
            "frequency_inventory_basis": "Synthetic source inventory",
        }
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("frequencies", "expected"),
    [
        ((100, 200, 1000, 2000), "PASS"),
        ((100, 500, 1000), "FAIL"),
        ((2001,), "FAIL"),
    ],
)
def test_frequency_inventory_coverage(frequencies, expected):
    checks = component_voltage_rating_checks(frequency_spec(frequencies), netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-frequency-coverage")).status == expected


def test_identity_and_inventory_validation():
    spec = frequency_spec((100,))
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/ripple-frequency-coverage")).status
        == "NOT_APPLICABLE"
    )
    data = spec.requirements[0].ripple_spectrum
    assert data is not None
    for change in ({"frequency_inventory_basis": None}, {"required_frequency_hz": (100, 100)}):
        with pytest.raises(ValidationError):
            CapacitorRippleSpectrum.model_validate({**data.model_dump(), **change})
