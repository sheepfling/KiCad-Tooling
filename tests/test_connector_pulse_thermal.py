"""Single-pulse connector temperature requires an applicable impedance bound."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_pulse_thermal import ConnectorPulseThermalBudget
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def thermal_budget() -> ConnectorPulseThermalBudget:
    return ConnectorPulseThermalBudget(
        maximum_initial_temperature_c=40,
        maximum_contact_temperature_c=56,
        impedance_valid_duration_s=1,
        maximum_impedance_c_per_w=10,
        initial_temperature_basis="Synthetic initial contact temperature bound",
        impedance_basis="Synthetic single-pulse impedance for the installed contact",
    )


@pytest.mark.parametrize(
    ("fault", "expected_scope", "expected_temperature"),
    (
        (None, "PASS", "PASS"),
        ("hot", "PASS", "FAIL"),
        ("duration", "FAIL", "NOT_APPLICABLE"),
        ("wrong-net", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    ),
)
def test_single_pulse_thermal(
    fault: str | None, expected_scope: str, expected_temperature: str
) -> None:
    pulse = pulse_limit()
    budget = thermal_budget()
    if fault == "hot":
        budget = budget.model_copy(update={"maximum_contact_temperature_c": 40})
    elif fault == "duration":
        budget = budget.model_copy(update={"impedance_valid_duration_s": 0.000001})
    item = contact().model_copy(
        update={"loss_limit": _limit(), "pulse_limit": pulse, "pulse_thermal_budget": budget}
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist(fault=fault))
    assert (
        next(row for row in rows if row.id.endswith("/pulse-thermal/scope")).status
        == expected_scope
    )
    assert (
        next(row for row in rows if row.id.endswith("/pulse-thermal/temperature")).status
        == expected_temperature
    )


def test_thermal_budget_requires_loss_and_pulse() -> None:
    with pytest.raises(ValidationError, match="reviewed loss and pulse"):
        type(contact()).model_validate(
            {**contact().model_dump(), "pulse_thermal_budget": thermal_budget()}
        )
