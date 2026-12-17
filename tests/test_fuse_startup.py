"""Synthetic fuse startup pulse boundaries."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_startup_models import FuseStartupPulse
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def startup():
    return FuseStartupPulse(
        maximum_pulse_a2s=9,
        minimum_pre_arcing_a2s=10,
        maximum_pulse_duration_s=0.01,
        rated_pulse_duration_s=0.02,
        stress_basis="Synthetic startup waveform",
        rating_basis="Synthetic minimum pre-arcing curve",
        matching_conditions_basis="Synthetic matched waveform and temperature",
    )


@pytest.mark.parametrize(
    ("change", "scope", "result"),
    [
        ({}, "PASS", "PASS"),
        ({"maximum_pulse_a2s": 10}, "PASS", "FAIL"),
        ({"maximum_pulse_duration_s": 0.03}, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_startup_pulse_bounds(change, scope, result):
    rating = fuse_rating().model_copy(update={"startup": startup().model_copy(update=change)})
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert next(c for c in checks if c.id.endswith("/fuse-startup-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/fuse-startup-pre-arcing")).status == result


def test_startup_requires_native_identity():
    rating = fuse_rating().model_copy(update={"startup": startup()})
    observed = fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-startup-" in c.id)
