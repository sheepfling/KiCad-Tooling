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


def _current_spectrum_spec(allowance):
    spec = _spec(0.375)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["allowable_total_current_a_rms"] = allowance
    entry["ripple_spectrum"]["total_current_rating_basis"] = "Synthetic broadband rating"
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("allowance, expected", ((3, "PASS"), (2.5, "FAIL")))
def test_total_rms_current_uses_squared_band_sum(allowance, expected):
    checks = component_voltage_rating_checks(_current_spectrum_spec(allowance), netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-spectrum-current")).status == expected


def test_total_rms_current_requires_basis_and_matching_identity():
    with pytest.raises(ValidationError, match="rating basis"):
        CapacitorRippleSpectrum(
            bands=(_band(100, 200, 1, 0.1),),
            allowable_loss_w=1,
            allowance_basis="Synthetic",
            spectrum_basis="Synthetic",
            allowable_total_current_a_rms=2,
        )
    checks = component_voltage_rating_checks(
        _current_spectrum_spec(3), netlist(fault="wrong-part-id")
    )
    assert (
        next(c for c in checks if c.id.endswith("/ripple-spectrum-current")).status
        == "NOT_APPLICABLE"
    )


def test_total_rms_equality_is_inclusive():
    spec = _current_spectrum_spec(6.25)
    entry = spec.requirements[0].model_dump()
    bands = entry["ripple_spectrum"]["bands"]
    bands[0]["maximum_current_a_rms"] = 3
    bands[1]["maximum_current_a_rms"] = 4
    spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    result = next(c for c in checks if c.id.endswith("/ripple-spectrum-current"))
    assert result.status == "PASS"
    assert result.observed == 0.64


def test_current_only_spectrum_does_not_invent_esr_or_thermal_allowance():
    spec = _current_spectrum_spec(3)
    entry = spec.requirements[0].model_dump()
    spectrum = entry["ripple_spectrum"]
    spectrum["allowable_loss_w"] = None
    spectrum["allowance_basis"] = None
    for band in spectrum["bands"]:
        band["maximum_esr_ohm"] = None
    spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    assert any(c.id.endswith("/ripple-spectrum-current") and c.status == "PASS" for c in checks)
    assert not any(c.id.endswith("/ripple-spectrum-loss") for c in checks)


def test_loss_spectrum_requires_every_esr_bound():
    with pytest.raises(ValidationError, match="ESR for every band"):
        CapacitorRippleSpectrum(
            bands=(
                CapacitorRippleBand(
                    minimum_hz=1, maximum_hz=2, maximum_current_a_rms=1, basis="Synthetic"
                ),
            ),
            allowable_loss_w=1,
            allowance_basis="Synthetic",
            spectrum_basis="Synthetic",
        )


def test_spectrum_requires_at_least_one_allowance():
    with pytest.raises(ValidationError, match="loss or total-current"):
        CapacitorRippleSpectrum(
            bands=(
                CapacitorRippleBand(
                    minimum_hz=1, maximum_hz=2, maximum_current_a_rms=1, basis="Synthetic"
                ),
            ),
            spectrum_basis="Synthetic",
        )


def test_band_order_does_not_change_loss_or_current_results():
    spec = _current_spectrum_spec(3)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["bands"] = tuple(reversed(entry["ripple_spectrum"]["bands"]))
    reordered = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    original = component_voltage_rating_checks(spec, netlist())
    changed = component_voltage_rating_checks(reordered, netlist())
    assert changed == original


@pytest.mark.parametrize(
    "low, high",
    ((200, 100), (0, 100), (100, float("inf")), (float("nan"), 100)),
)
def test_invalid_frequency_bounds_are_rejected(low, high):
    with pytest.raises(ValidationError):
        _band(low, high, 1, 0.1)


def test_spectrum_cannot_mix_with_single_current_model() -> None:
    from tests.test_component_ripple_current import ripple_spec

    spec = ripple_spec(1)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"] = _spectrum(0.375).model_dump()
    with pytest.raises(ValidationError, match="single ripple-current model"):
        type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
