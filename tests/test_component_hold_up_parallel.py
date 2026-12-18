"""Parallel loads reduce constant-current hold-up and increase series drop."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorHoldUpEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("duration", "expected"), ((0.009, "PASS"), (0.01, "FAIL")))
def test_parallel_current_reduces_hold_up(duration, expected):
    envelope = CapacitorHoldUpEnvelope.model_validate(
        {
            **hold_up(duration).model_dump(),
            "maximum_series_resistance_ohm": 1,
            "series_resistance_basis": "Synthetic series resistance",
            "maximum_parallel_current_a": 0.1,
            "parallel_current_basis": "Synthetic leakage",
        }
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(c for c in checks if c.id.endswith("/hold-up-duration"))
    assert check.status == expected
    assert check.observed == pytest.approx(0.009)


def test_parallel_current_requires_reviewed_basis():
    with pytest.raises(ValidationError, match="value and basis"):
        CapacitorHoldUpEnvelope.model_validate(
            {**hold_up(1).model_dump(), "maximum_parallel_current_a": 0.1}
        )
