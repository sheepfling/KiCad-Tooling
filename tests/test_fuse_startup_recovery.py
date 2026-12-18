"""Repetitive fuse startup requires reviewed recovery-period coverage."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_startup_models import FuseStartupRecoveryScope
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("period,status", [(0.11, "PASS"), (0.1, "FAIL"), (0.005, "FAIL")])
def test_startup_recovery_period(period: float, status: str) -> None:
    pulse = startup().model_copy(
        update={
            "recovery_scope": FuseStartupRecoveryScope(
                minimum_operating_period_s=period,
                rated_minimum_recovery_period_s=0.1,
                basis="Synthetic start-to-start recovery requirement",
            )
        }
    )
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update={"startup": pulse})), fuse_netlist()
    )
    assert next(c for c in checks if c.id.endswith("/fuse-startup-recovery")).status == status


def test_recovery_requires_native_identity() -> None:
    pulse = startup().model_copy(
        update={
            "recovery_scope": FuseStartupRecoveryScope(
                minimum_operating_period_s=0.1,
                rated_minimum_recovery_period_s=0.1,
                basis="Synthetic recovery",
            )
        }
    )
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update={"startup": pulse})),
        fuse_netlist().model_copy(update={"dnp_components": ("F1",)}),
    )
    assert (
        next(c for c in checks if c.id.endswith("/fuse-startup-recovery")).status
        == "NOT_APPLICABLE"
    )
