"""Signed MOSFET rating bounds use inclusive, conservative interval arithmetic."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.mosfet_signed_stress import signed_voltage_check
from kicad_tooling.hwrepo.mosfet_stress_models import MosfetSignedRating, MosfetVoltageInterval

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    ("positive", "negative", "status"),
    [
        pytest.param((0.0, 12.0), (0.0, 3.0), "PASS", id="inclusive-both-limits"),
        pytest.param((0.0, 12.1), (0.0, 3.0), "FAIL", id="positive-overvoltage"),
        pytest.param((0.0, 12.0), (0.0, 3.1), "FAIL", id="negative-overvoltage"),
        pytest.param((0.3, 0.3), (0.2, 0.2), "PASS", id="decimal-difference"),
        pytest.param((1e308, 1e308), (-1e308, -1e308), "FAIL", id="overflow"),
    ],
)
def test_signed_bounds(
    positive: tuple[float, float], negative: tuple[float, float], status: str
) -> None:
    result = signed_voltage_check(
        MosfetVoltageInterval(minimum_v=positive[0], maximum_v=positive[1]),
        MosfetVoltageInterval(minimum_v=negative[0], maximum_v=negative[1]),
        MosfetSignedRating(minimum_v=-3, maximum_v=12, basis="Synthetic reviewed limits"),
        check_id="signed",
    )
    assert result.status == status


@pytest.mark.parametrize("bounds", [(0, 12), (-3, 0), (12, -3)])
def test_signed_rating_requires_limits_on_both_sides_of_zero(bounds: tuple[float, float]) -> None:
    with pytest.raises(ValidationError):
        MosfetSignedRating(minimum_v=bounds[0], maximum_v=bounds[1], basis="Synthetic")
