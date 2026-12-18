"""Fuse startup current envelopes bound the declared I²t."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_startup_models import FuseStartupCurrentEnvelope
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "current,duration,status",
    [(30, 0.01, "PASS"), (31, 0.01, "FAIL"), (1, 0.011, "FAIL")],
)
def test_startup_current_envelope(current: float, duration: float, status: str) -> None:
    pulse = startup().model_copy(
        update={
            "current_envelope": FuseStartupCurrentEnvelope(
                maximum_current_a=current,
                maximum_duration_s=duration,
                basis="Synthetic rectangular startup bound",
            )
        }
    )
    rating = fuse_rating().model_copy(update={"startup": pulse})
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert next(c for c in checks if c.id.endswith("/fuse-startup-envelope")).status == status
