"""Reviewed connector current derating is bounded and never extrapolated."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_current_derating import (
    ConnectorCurrentDerating,
    ConnectorCurrentDeratingPoint,
)
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def derating() -> ConnectorCurrentDerating:
    return ConnectorCurrentDerating(
        maximum_operating_temperature_c=60,
        temperature_basis="Synthetic contact operating temperature",
        curve_basis="Synthetic current derating curve",
        points=(
            ConnectorCurrentDeratingPoint(temperature_c=20, allowable_current_a=2),
            ConnectorCurrentDeratingPoint(temperature_c=100, allowable_current_a=1),
        ),
    )


@pytest.mark.parametrize(
    ("temperature", "current", "fault", "scope", "result"),
    (
        (60, 1.2, None, "PASS", "PASS"),
        (60, 1.21, None, "PASS", "FAIL"),
        (101, 1, None, "FAIL", "NOT_APPLICABLE"),
        (60, 1, "wrong-net", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    ),
)
def test_derating_scope_and_current(
    temperature: float, current: float, fault: str | None, scope: str, result: str
) -> None:
    curve = derating().model_copy(update={"maximum_operating_temperature_c": temperature})
    item = contact(maximum_expected_current_a=current).model_copy(
        update={"current_derating": curve}
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist(fault=fault))
    assert next(row for row in rows if row.id.endswith("/current-derating/scope")).status == scope
    assert (
        next(row for row in rows if row.id.endswith("/current-derating/current")).status == result
    )


def test_derating_rejects_increasing_curve() -> None:
    curve = derating()
    with pytest.raises(ValidationError, match="must not increase"):
        ConnectorCurrentDerating.model_validate(
            {
                **curve.model_dump(),
                "points": (
                    curve.points[0],
                    curve.points[1].model_copy(update={"allowable_current_a": 3}),
                ),
            }
        )


@pytest.mark.parametrize(("temperature", "expected"), ((51, "PASS"), (50.9, "FAIL")))
def test_derating_linked_contact_temperature(temperature: float, expected: str) -> None:
    from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]

    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic contact thermal model",
    )
    curve = derating().model_copy(
        update={
            "thermal_reference": "contact",
            "maximum_operating_temperature_c": temperature,
        }
    )
    item = contact().model_copy(
        update={"current_derating": curve, "thermal_limit": thermal, "loss_limit": _limit()}
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert (
        next(row for row in rows if row.id.endswith("/current-derating/thermal-reference")).status
        == expected
    )


@pytest.mark.parametrize(("temperature", "expected"), ((56, "PASS"), (55, "FAIL")))
def test_derating_linked_peak_temperature(temperature: float, expected: str) -> None:
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_pulse_thermal import thermal_budget

    curve = derating().model_copy(
        update={
            "thermal_reference": "contact-peak",
            "maximum_operating_temperature_c": temperature,
        }
    )
    item = contact().model_copy(
        update={
            "current_derating": curve,
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "pulse_thermal_budget": thermal_budget(),
        }
    )
    item = type(item).model_validate(item.model_dump())
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert (
        next(row for row in rows if row.id.endswith("/current-derating/thermal-reference")).status
        == expected
    )
