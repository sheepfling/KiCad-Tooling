"""Synthetic fuse clearing-time boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_time_models import FuseClearingTime
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def clearing_time():
    return FuseClearingTime(
        minimum_fault_current_a=100,
        maximum_fault_current_a=500,
        curve_minimum_current_a=100,
        curve_maximum_current_a=500,
        maximum_total_clearing_time_s=0.1,
        allowable_fault_duration_s=0.1,
        fault_basis="Synthetic fault range",
        curve_basis="Synthetic maximum total clearing curve",
        withstand_basis="Synthetic circuit withstand",
    )


@pytest.mark.parametrize(
    ("change", "scope", "result"),
    [
        ({}, "PASS", "PASS"),
        ({"maximum_total_clearing_time_s": 0.101}, "PASS", "FAIL"),
        ({"minimum_fault_current_a": 99}, "FAIL", "NOT_APPLICABLE"),
        ({"maximum_fault_current_a": 501}, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_clearing_time_bounds(change, scope, result):
    rating = fuse_rating().model_copy(
        update={"clearing_time": clearing_time().model_copy(update=change)}
    )
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert next(c for c in checks if c.id.endswith("/fuse-clearing-time-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/fuse-clearing-time")).status == result


def test_time_requires_identity_and_ordered_ranges():
    rating = fuse_rating().model_copy(update={"clearing_time": clearing_time()})
    checks = component_power_rating_checks(
        fuse_spec(rating), fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-clearing-time" in c.id)
    with pytest.raises(ValidationError):
        FuseClearingTime.model_validate(
            {**clearing_time().model_dump(), "curve_minimum_current_a": 501}
        )
