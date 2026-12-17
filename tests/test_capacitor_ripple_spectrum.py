"""Frequency-banded capacitor ripple loss controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_spectrum_models import (
    CapacitorRippleBand,
    CapacitorRippleSpectrum,
)
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _band(low, high, current, esr):
    return CapacitorRippleBand(
        minimum_hz=low,
        maximum_hz=high,
        maximum_current_a_rms=current,
        maximum_esr_ohm=esr,
        basis="Synthetic frequency and temperature bound",
    )


def _spectrum(allowance):
    return CapacitorRippleSpectrum(
        bands=(_band(100, 200, 1, 0.1), _band(1000, 2000, 2, 0.05)),
        allowable_loss_w=allowance,
        allowance_basis="Synthetic thermal allowance",
        spectrum_basis="Synthetic disjoint RMS bands",
    )


def _spec(allowance):
    spec = requirement()
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"] = _spectrum(allowance).model_dump()
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("allowance, expected", ((0.375, "PASS"), (0.374, "FAIL")))
def test_spectrum_sums_band_losses(allowance, expected):
    checks = component_voltage_rating_checks(_spec(allowance), netlist())
    assert (
        next(check for check in checks if check.id.endswith("/ripple-spectrum-loss")).status
        == expected
    )


def test_spectrum_requires_matching_native_part():
    checks = component_voltage_rating_checks(_spec(0.3), netlist(fault="wrong-part-id"))
    assert (
        next(check for check in checks if check.id.endswith("/ripple-spectrum-loss")).status
        == "NOT_APPLICABLE"
    )


def test_overlapping_bands_rejected():
    with pytest.raises(ValidationError, match="must not overlap"):
        CapacitorRippleSpectrum(
            bands=(_band(100, 200, 1, 0.1), _band(200, 300, 1, 0.1)),
            allowable_loss_w=1,
            allowance_basis="Synthetic",
            spectrum_basis="Synthetic",
        )


def test_single_esr_and_spectrum_cannot_be_combined():
    spec = _spec(0.375)
    entry = spec.requirements[0].model_dump()
    entry["ripple_esr_max_ohm"] = 0.1
    with pytest.raises(ValidationError, match="single ESR loss model"):
        type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


def test_spectrum_requires_capacitor():
    spec = _spec(0.375)
    entry = spec.requirements[0].model_dump()
    entry["expected_symbol"] = "Device:R"
    with pytest.raises(ValidationError, match="recognized capacitor"):
        type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
