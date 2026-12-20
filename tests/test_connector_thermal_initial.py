"""Linked initial temperature must cover the declared DC steady state."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_pulse_thermal import thermal_budget

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("initial", "expected"), ((51, "PASS"), (50.9, "FAIL")))
def test_initial_covers_steady_state(initial: float, expected: str) -> None:
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic DC contact thermal model",
        maximum_external_heat_w=0.0,
        external_heat_basis="Synthetic zero external heat",
    )
    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "thermal_limit": thermal,
            "pulse_thermal_budget": thermal_budget().model_copy(
                update={
                    "initial_thermal_reference": "steady-state",
                    "maximum_initial_temperature_c": initial,
                    "maximum_contact_temperature_c": 67,
                }
            ),
        }
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert (
        next(row for row in rows if row.id.endswith("/thermal/initial-temperature")).status
        == expected
    )
    assert next(row for row in rows if row.id.endswith("/pulse-thermal/temperature")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_linked_initial_requires_thermal_limit() -> None:
    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "pulse_thermal_budget": thermal_budget().model_copy(
                update={"initial_thermal_reference": "steady-state"}
            ),
        }
    )
    with pytest.raises(ValidationError, match="requires a contact thermal limit"):
        type(item).model_validate(item.model_dump())


@pytest.mark.parametrize(("initial", "expected"), ((51, "FAIL"), (58, "PASS")))
def test_initial_covers_periodic_mean_square(initial: float, expected: str) -> None:
    from tests.test_connector_contact_repetition import repetition_limit

    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic periodic thermal model",
    )
    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "repetition_limit": repetition_limit().model_copy(update={"minimum_period_s": 0.02}),
            "thermal_limit": thermal,
            "pulse_thermal_budget": thermal_budget().model_copy(
                update={
                    "initial_thermal_reference": "steady-state",
                    "maximum_initial_temperature_c": initial,
                }
            ),
        }
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    result = next(row for row in rows if row.id.endswith("/thermal/initial-temperature"))
    assert result.status == expected
    assert result.observed == 58


def test_invalid_train_cannot_establish_initial_temperature() -> None:
    from kicad_tooling.hwrepo.connector_thermal_initial import connector_initial_temperature_check
    from tests.test_connector_contact_repetition import repetition_limit

    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "repetition_limit": repetition_limit().model_copy(update={"minimum_period_s": 0.001}),
            "thermal_limit": ConnectorContactThermalLimit(
                maximum_ambient_c=50,
                maximum_contact_temperature_c=100,
                thermal_resistance_c_per_w=10,
                basis="Synthetic periodic thermal model",
            ),
            "pulse_thermal_budget": thermal_budget().model_copy(
                update={"initial_thermal_reference": "steady-state"}
            ),
        }
    )
    result = connector_initial_temperature_check(item, "thermal", applicable=True)
    assert result is not None and result.status == "NOT_APPLICABLE"
