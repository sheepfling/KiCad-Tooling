"""Periodic contact temperature requires a matching pulse-train envelope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_periodic_thermal import ConnectorPeriodicThermalBudget
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_pulse_thermal import thermal_budget

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _contact():
    from kicad_tooling.hwrepo.connector_contact_repetition import ConnectorContactRepetitionLimit

    repetition = ConnectorContactRepetitionLimit(
        minimum_period_s=0.1,
        rated_minimum_period_s=0.1,
        maximum_idle_current_a=0,
        allowable_rms_current_a=2,
        basis="Synthetic pulse train",
    )
    periodic = ConnectorPeriodicThermalBudget(
        minimum_valid_period_s=0.1,
        maximum_valid_duration_s=0.01,
        maximum_peak_impedance_c_per_w=20,
        basis="Synthetic periodic peak impedance",
    )
    return contact().model_copy(
        update={
            "loss_limit": _limit(),
            "pulse_limit": pulse_limit(),
            "repetition_limit": repetition,
            "pulse_thermal_budget": thermal_budget().model_copy(
                update={"maximum_contact_temperature_c": 72}
            ),
            "periodic_thermal_budget": periodic,
        }
    )


@pytest.mark.parametrize(
    ("fault", "scope", "temperature"),
    (
        (None, "PASS", "PASS"),
        ("hot", "PASS", "FAIL"),
        ("period", "FAIL", "NOT_APPLICABLE"),
        ("duration", "FAIL", "NOT_APPLICABLE"),
        ("wrong-net", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    ),
)
def test_periodic_temperature(fault: str | None, scope: str, temperature: str) -> None:
    item = _contact()
    if fault == "hot":
        item = item.model_copy(update={"pulse_thermal_budget": thermal_budget()})
    elif fault == "period":
        assert item.repetition_limit is not None
        item = item.model_copy(
            update={
                "repetition_limit": item.repetition_limit.model_copy(
                    update={"minimum_period_s": 0.09}
                )
            }
        )
    elif fault == "duration":
        assert item.periodic_thermal_budget is not None
        item = item.model_copy(
            update={
                "periodic_thermal_budget": item.periodic_thermal_budget.model_copy(
                    update={"maximum_valid_duration_s": 0.009}
                )
            }
        )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist(fault=fault))
    assert next(row for row in rows if row.id.endswith("/periodic-thermal/scope")).status == scope
    assert (
        next(row for row in rows if row.id.endswith("/periodic-thermal/temperature")).status
        == temperature
    )


def test_periodic_requires_repetition_and_temperature_basis() -> None:
    item = _contact()
    with pytest.raises(ValidationError, match="temperature and repetition"):
        type(item).model_validate({**item.model_dump(), "repetition_limit": None})
