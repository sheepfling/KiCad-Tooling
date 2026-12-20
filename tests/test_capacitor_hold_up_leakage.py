"""Bound constant-current hold-up with voltage-dependent leakage."""

import math

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorHoldUpEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("duration", "status"), ((0.0105, "PASS"), (0.0106, "FAIL")))
def test_leakage_reduces_hold_up(duration: float, status: str) -> None:
    # C = 1 mF, I = 0.1 A, G = 0.01 S, V = 10 to 8 V.
    envelope = hold_up(duration).model_copy(
        update={"maximum_leakage_conductance_s": 0.01, "leakage_conductance_basis": "Synthetic"}
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    result = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(item for item in result if item.id.endswith("/hold-up-duration"))
    assert check.observed == pytest.approx(0.1 * math.log(0.2 / 0.18))
    assert check.status == status


def test_leakage_requires_basis() -> None:
    envelope = hold_up(1)
    with pytest.raises(ValidationError):
        CapacitorHoldUpEnvelope.model_validate(
            {**envelope.model_dump(), "maximum_leakage_conductance_s": 0.01}
        )


@pytest.mark.parametrize(("resistance", "expected"), ((1, "PASS"), (25, "FAIL")))
def test_leakage_and_series_drop_share_cutoff(resistance: float, expected: str) -> None:
    envelope = CapacitorHoldUpEnvelope.model_validate(
        {
            **hold_up(0.009).model_dump(),
            "maximum_leakage_conductance_s": 0.01,
            "leakage_conductance_basis": "Synthetic conductance",
            "maximum_series_resistance_ohm": resistance,
            "series_resistance_basis": "Synthetic series resistance",
        }
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(item for item in checks if item.id.endswith("/hold-up-duration"))
    assert check.status == expected
    duration = 0.1 * math.log(0.2 / (0.18 + 0.001 * resistance))
    assert check.observed == pytest.approx(max(duration, 0))


def test_leakage_does_not_override_native_identity() -> None:
    envelope = hold_up(1).model_copy(
        update={"maximum_leakage_conductance_s": 0.01, "leakage_conductance_basis": "Synthetic"}
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    result = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault="wrong-part-id")
    )
    assert (
        next(item for item in result if item.id.endswith("/hold-up-duration")).status
        == "NOT_APPLICABLE"
    )
