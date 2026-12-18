"""Exercise closed fuse clearing intervals, gaps, and energy bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_models import FuseClearingCurveInterval
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def interval(lower, upper, energy=20):
    return FuseClearingCurveInterval(
        minimum_current_a=lower,
        maximum_current_a=upper,
        maximum_total_clearing_a2s=energy,
        basis="Synthetic curve interval",
    )


@pytest.mark.parametrize(
    ("intervals", "coverage", "bound"),
    (
        ((interval(100, 300), interval(300, 500)), "PASS", "PASS"),
        ((interval(301, 500), interval(100, 300)), "FAIL", "NOT_APPLICABLE"),
        ((interval(100, 350), interval(300, 500, 21)), "PASS", "FAIL"),
        ((interval(101, 500),), "FAIL", "NOT_APPLICABLE"),
        ((interval(100, 499),), "FAIL", "NOT_APPLICABLE"),
    ),
)
def test_curve_coverage_and_bound(intervals, coverage, bound):
    coordination = clearing().model_copy(update={"curve_intervals": intervals})
    rating = fuse_rating().model_copy(update={"clearing": coordination})
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert (
        next(c for c in checks if c.id.endswith("/fuse-clearing-curve-coverage")).status == coverage
    )
    assert next(c for c in checks if c.id.endswith("/fuse-clearing-curve-bound")).status == bound
    checks = component_power_rating_checks(
        fuse_spec(rating), fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-clearing-curve-" in c.id)


def test_reversed_interval_is_invalid():
    with pytest.raises(ValidationError, match="ordered"):
        interval(500, 100)
