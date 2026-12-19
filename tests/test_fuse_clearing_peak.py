"""Piecewise fuse peak bounds cover the entire fault range."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_peak_models import (
    FuseClearingPeak,
    FuseClearingPeakInterval,
)
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def peak_clearing(*, gap: bool = False, maximum: float = 100):
    intervals = tuple(
        FuseClearingPeakInterval(
            minimum_current_a=lo,
            maximum_current_a=hi,
            maximum_peak_current_a=peak,
            basis="Synthetic interval",
        )
        for lo, hi, peak in ((100, 300, 90), (301 if gap else 300, 500, maximum))
    )
    return clearing().model_copy(
        update={
            "peak": FuseClearingPeak(
                maximum_peak_current_a=100,
                basis="Synthetic peak bound",
                conditions_basis="Synthetic fault",
                intervals=intervals,
            )
        }
    )


@pytest.mark.parametrize(
    ("gap", "maximum", "coverage", "bound"),
    [
        (False, 100, "PASS", "PASS"),
        (False, 101, "PASS", "FAIL"),
        (True, 100, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_peak_coverage_and_bound(gap: bool, maximum: float, coverage: str, bound: str) -> None:
    spec = fuse_spec(
        fuse_rating().model_copy(update={"clearing": peak_clearing(gap=gap, maximum=maximum)})
    )
    checks = component_power_rating_checks(spec, fuse_netlist())
    assert (
        next(c for c in checks if c.id.endswith("/fuse-clearing-peak-coverage")).status == coverage
    )
    assert next(c for c in checks if c.id.endswith("/fuse-clearing-peak-bound")).status == bound
    missing = component_power_rating_checks(
        spec, fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in missing if "/fuse-clearing-peak-" in c.id)


def test_peak_interval_requires_ordered_bounds() -> None:
    with pytest.raises(ValidationError, match="bounds must be ordered"):
        FuseClearingPeakInterval(
            minimum_current_a=2, maximum_current_a=1, maximum_peak_current_a=3, basis="Synthetic"
        )
