"""Startup time-current coverage and strict pre-arcing margin."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_startup_models import FuseStartupCurrentEnvelope
from kicad_tooling.hwrepo.fuse_startup_time_models import FuseStartupTimeCurve
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def time_curve(*, gap: bool = False, minimum: float = 0.02) -> FuseStartupTimeCurve:
    return FuseStartupTimeCurve.model_validate(
        {
            "maximum_current_a": 30,
            "current_basis": "Synthetic startup current bound",
            "matching_conditions_basis": "Synthetic cold-start waveform and temperature",
            "intervals": (
                {
                    "minimum_current_a": 0,
                    "maximum_current_a": 10,
                    "minimum_pre_arcing_time_s": 1,
                    "basis": "Synthetic low range",
                },
                {
                    "minimum_current_a": 11 if gap else 10,
                    "maximum_current_a": 30,
                    "minimum_pre_arcing_time_s": minimum,
                    "basis": "Synthetic high range",
                },
            ),
        }
    )


@pytest.mark.parametrize(
    ("gap", "minimum", "coverage", "margin"),
    [
        (False, 0.02, "PASS", "PASS"),
        (False, 0.01, "PASS", "FAIL"),
        (True, 0.02, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_startup_time_margin(gap: bool, minimum: float, coverage: str, margin: str) -> None:
    pulse = startup().model_copy(update={"time_curve": time_curve(gap=gap, minimum=minimum)})
    spec = fuse_spec(fuse_rating().model_copy(update={"startup": pulse}))
    checks = component_power_rating_checks(spec, fuse_netlist())
    assert (
        next(c for c in checks if c.id.endswith("/fuse-startup-time-coverage")).status == coverage
    )
    assert next(c for c in checks if c.id.endswith("/fuse-startup-time-margin")).status == margin
    checks = component_power_rating_checks(
        spec, fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-startup-time-" in c.id)


def test_startup_time_intervals_require_ordered_bounds() -> None:
    data = time_curve().model_dump()
    data["intervals"][0]["minimum_current_a"] = 11
    with pytest.raises(ValidationError, match="bounds must be ordered"):
        FuseStartupTimeCurve.model_validate(data)


@pytest.mark.parametrize(("current", "duration"), [(31, 0.01), (30, 0.011)])
def test_time_curve_covers_declared_current_envelope(current: float, duration: float) -> None:
    pulse = startup().model_copy(
        update={
            "time_curve": time_curve(),
            "current_envelope": FuseStartupCurrentEnvelope(
                maximum_current_a=current, maximum_duration_s=duration, basis="Synthetic"
            ),
        }
    )
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update={"startup": pulse})), fuse_netlist()
    )
    assert next(c for c in checks if c.id.endswith("/fuse-startup-time-coverage")).status == "FAIL"
    assert (
        next(c for c in checks if c.id.endswith("/fuse-startup-time-margin")).status
        == "NOT_APPLICABLE"
    )
