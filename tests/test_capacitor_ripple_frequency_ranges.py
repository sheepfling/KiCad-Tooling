"""Continuous ripple ranges must fit a complete reviewed band."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_frequency_range import CapacitorRippleFrequencyRange
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_spectrum import _spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def range_spec(low: int, high: int):
    spec = _spec(1)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["required_frequency_ranges"] = (
        {"minimum_hz": low, "maximum_hz": high, "basis": "Synthetic oscillator tolerance"},
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    ((100, 200, "PASS"), (110, 190, "PASS"), (99, 200, "FAIL"), (150, 1000, "FAIL")),
)
def test_continuous_range_requires_full_band_coverage(low: int, high: int, expected: str) -> None:
    spec = range_spec(low, high)
    rows = component_voltage_rating_checks(spec, netlist())
    assert (
        next(row for row in rows if row.id.endswith("/ripple-frequency-coverage")).status
        == expected
    )


def test_reversed_frequency_range_is_rejected() -> None:
    with pytest.raises(ValidationError, match="ordered"):
        CapacitorRippleFrequencyRange(minimum_hz=200, maximum_hz=100, basis="Synthetic")


def test_range_order_does_not_change_report() -> None:
    spec = range_spec(1, 99)
    entry = spec.requirements[0].model_dump()
    ranges = entry["ripple_spectrum"]["required_frequency_ranges"]
    entry["ripple_spectrum"]["required_frequency_ranges"] = (
        *ranges,
        {"minimum_hz": 201, "maximum_hz": 999, "basis": "Synthetic gap"},
    )
    first = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    entry["ripple_spectrum"]["required_frequency_ranges"] = tuple(
        reversed(entry["ripple_spectrum"]["required_frequency_ranges"])
    )
    second = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    assert component_voltage_rating_checks(first, netlist()) == component_voltage_rating_checks(
        second, netlist()
    )
