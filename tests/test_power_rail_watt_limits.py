"""Reviewed rail watt limits use maximum voltage and simultaneous loads."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerLoad, PowerRail
from tests.test_power_budget_duration import _analysis

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def rail():
    return PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=2,
        peak_limit_a=5,
        peak_duration_limit_s=0.01,
        maximum_power_voltage_v=6,
        continuous_limit_w=6,
        peak_limit_w=18,
        power_limit_basis="Synthetic converter output envelope",
        loads=(
            PowerLoad(id="load", basis="Synthetic load", steady_a=1, startup_a=3, startup_s=0.005),
        ),
    )


@pytest.mark.parametrize(
    ("continuous", "peak", "expected"),
    [
        (6, 18, ("PASS", "PASS")),
        (5.99, 18, ("FAIL", "PASS")),
        (6, 17.99, ("PASS", "FAIL")),
    ],
)
def test_watt_limits(continuous, peak, expected):
    configured = rail().model_copy(update={"continuous_limit_w": continuous, "peak_limit_w": peak})
    checks = power_budget_checks(_analysis(configured))
    assert tuple(c.status for c in checks if c.id.endswith("watt-limit")) == expected
    assert tuple(c.observed for c in checks if c.id.endswith("watt-limit")) == (6, 18)


def test_watt_limits_require_reviewed_voltage_and_basis():
    for update in (
        {"power_limit_basis": None},
        {"maximum_power_voltage_v": None},
        {"maximum_power_voltage_v": 4},
        {"peak_limit_w": 5},
    ):
        with pytest.raises(ValidationError):
            PowerRail.model_validate({**rail().model_dump(), **update})
