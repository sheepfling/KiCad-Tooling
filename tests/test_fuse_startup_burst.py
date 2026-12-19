"""Repeated fuse startup must fit a reviewed burst rating."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_startup_burst_models import FuseStartupBurst
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def burst() -> FuseStartupBurst:
    return FuseStartupBurst(
        maximum_pulse_count=3,
        maximum_burst_duration_s=1,
        minimum_start_period_s=0.1,
        rated_maximum_pulse_count=3,
        rated_maximum_burst_duration_s=1,
        rated_minimum_start_period_s=0.1,
        minimum_burst_pre_arcing_a2s=10,
        stress_basis="Synthetic pulse train",
        rating_basis="Synthetic burst rating",
        matching_conditions_basis="Synthetic waveform and temperature",
    )


@pytest.mark.parametrize(
    ("updates", "scope", "energy"),
    [
        ({}, "PASS", "PASS"),
        ({"minimum_burst_pre_arcing_a2s": 3}, "PASS", "FAIL"),
        ({"maximum_pulse_count": 4}, "FAIL", "NOT_APPLICABLE"),
        ({"maximum_burst_duration_s": 2}, "FAIL", "NOT_APPLICABLE"),
        ({"minimum_start_period_s": 0.05}, "FAIL", "NOT_APPLICABLE"),
        ({"maximum_burst_duration_s": 0.001}, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_burst_scope_and_energy(updates: dict[str, float], scope: str, energy: str) -> None:
    pulse = startup().model_copy(
        update={"maximum_pulse_a2s": 1, "burst": burst().model_copy(update=updates)}
    )
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update={"startup": pulse})), fuse_netlist()
    )
    assert next(c for c in checks if c.id.endswith("/fuse-startup-burst-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/fuse-startup-burst-energy")).status == energy


def test_burst_requires_native_identity_and_multiple_pulses() -> None:
    pulse = startup().model_copy(update={"burst": burst()})
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update={"startup": pulse})),
        fuse_netlist().model_copy(update={"dnp_components": ("F1",)}),
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-startup-burst-" in c.id)
    with pytest.raises(ValidationError):
        FuseStartupBurst.model_validate({**burst().model_dump(), "maximum_pulse_count": 1})
