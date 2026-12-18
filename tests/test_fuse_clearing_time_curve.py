"""Synthetic piecewise fuse clearing-time coverage and limit checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_time_curve import clearing_time_curve_checks
from kicad_tooling.hwrepo.fuse_clearing_time_models import (
    FuseClearingTime,
    FuseClearingTimeInterval,
)
from tests.test_fuse_clearing_time import clearing_time
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def time_curve(intervals):
    return FuseClearingTime.model_validate(
        {
            **clearing_time().model_dump(),
            "curve_intervals": tuple(
                FuseClearingTimeInterval(
                    minimum_current_a=a,
                    maximum_current_a=b,
                    maximum_total_clearing_time_s=t,
                    basis="Synthetic upper time bound",
                )
                for a, b, t in intervals
            ),
        }
    )


@pytest.mark.parametrize(
    ("intervals", "expected"),
    [
        (((100, 300, 0.1), (300, 500, 0.09)), ("PASS", "PASS")),
        (((100, 299, 0.1), (300, 500, 0.09)), ("FAIL", "NOT_APPLICABLE")),
        (((101, 500, 0.1),), ("FAIL", "NOT_APPLICABLE")),
        (((100, 499, 0.1),), ("FAIL", "NOT_APPLICABLE")),
        (((100, 500, 0.101),), ("PASS", "FAIL")),
        (((100, 500, 0.1), (300, 400, 0.2)), ("PASS", "FAIL")),
    ],
)
def test_time_curve_boundaries(intervals, expected):
    timing = time_curve(intervals)
    assert tuple(c.status for c in clearing_time_curve_checks(timing, "test", True)) == expected
    assert all(
        c.status == "NOT_APPLICABLE" for c in clearing_time_curve_checks(timing, "test", False)
    )


def test_time_curve_reaches_electrical_checks_and_requires_fitted_identity():
    rating = fuse_rating().model_copy(
        update={"clearing_time": time_curve(((100, 299, 0.1), (300, 500, 0.1)))}
    )
    for observed, expected in (
        (fuse_netlist(), "FAIL"),
        (fuse_netlist().model_copy(update={"dnp_components": ("F1",)}), "NOT_APPLICABLE"),
    ):
        checks = component_power_rating_checks(fuse_spec(rating), observed)
        assert (
            next(c for c in checks if c.id.endswith("/fuse-clearing-time-curve-coverage")).status
            == expected
        )


def test_invalid_interval_and_legacy_configuration():
    with pytest.raises(ValidationError, match="ordered"):
        time_curve(((500, 100, 0.1),))
    assert not clearing_time_curve_checks(clearing_time(), "test", True)
