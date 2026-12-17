"""Synthetic total-clearing I²t and applicability boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_models import FuseClearingCoordination
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def clearing():
    return FuseClearingCoordination(
        minimum_fault_current_a=100,
        maximum_fault_current_a=500,
        clearing_bound_minimum_current_a=100,
        clearing_bound_maximum_current_a=500,
        maximum_total_clearing_a2s=20,
        minimum_withstand_a2s=20,
        fault_basis="Synthetic fault range",
        clearing_basis="Synthetic total clearing envelope",
        withstand_basis="Synthetic protected conductor withstand",
    )


def test_clearing_bound_and_scope():
    for update, scope, result in (
        ({}, "PASS", "PASS"),
        ({"maximum_total_clearing_a2s": 21}, "PASS", "FAIL"),
        ({"minimum_fault_current_a": 99}, "FAIL", "NOT_APPLICABLE"),
        ({"maximum_fault_current_a": 501}, "FAIL", "NOT_APPLICABLE"),
    ):
        rating = fuse_rating().model_copy(update={"clearing": clearing().model_copy(update=update)})
        checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
        assert next(c for c in checks if c.id.endswith("/fuse-clearing-scope")).status == scope
        assert next(c for c in checks if c.id.endswith("/fuse-clearing-withstand")).status == result


def test_clearing_requires_fitted_identity():
    rating = fuse_rating().model_copy(update={"clearing": clearing()})
    observed = fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-clearing-" in c.id)


def test_clearing_rejects_reversed_ranges():
    for update in ({"minimum_fault_current_a": 501}, {"clearing_bound_minimum_current_a": 501}):
        with pytest.raises(ValidationError):
            FuseClearingCoordination.model_validate({**clearing().model_dump(), **update})
