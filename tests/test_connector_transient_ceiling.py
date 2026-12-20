"""Transient contact temperature respects every reviewed contact ceiling."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_periodic_thermal import _contact  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_pulse_thermal import thermal_budget

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("periodic", (False, True))
@pytest.mark.parametrize("ceiling,expected", ((72, "PASS"), (55, "FAIL")))
def test_transient_respects_steady_contact_ceiling(
    periodic: bool, ceiling: float, expected: str
) -> None:
    item = (
        _contact()
        if periodic
        else contact().model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "pulse_thermal_budget": thermal_budget(),
            }
        )
    )
    assert item.pulse_thermal_budget is not None
    item = item.model_copy(
        update={
            "thermal_limit": ConnectorContactThermalLimit(
                maximum_ambient_c=40,
                maximum_contact_temperature_c=ceiling,
                thermal_resistance_c_per_w=10,
                basis="Synthetic installed contact ceiling",
            ),
            "pulse_thermal_budget": item.pulse_thermal_budget.model_copy(
                update={"maximum_contact_temperature_c": 100}
            ),
        }
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    suffix = "/periodic-thermal/temperature" if periodic else "/pulse-thermal/temperature"
    assert next(row for row in rows if row.id.endswith(suffix)).status == expected


@pytest.mark.parametrize("periodic", (False, True))
def test_peak_derating_requires_contact_temperature_ceiling(periodic: bool) -> None:
    from tests.test_connector_current_derating import derating

    item = (
        _contact()
        if periodic
        else contact().model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "pulse_thermal_budget": thermal_budget(),
            }
        )
    )
    item = item.model_copy(
        update={
            "thermal_limit": ConnectorContactThermalLimit(
                maximum_ambient_c=40,
                maximum_contact_temperature_c=55,
                thermal_resistance_c_per_w=10,
                basis="Synthetic contact ceiling",
            ),
            "current_derating": derating().model_copy(
                update={"thermal_reference": "contact-peak", "maximum_operating_temperature_c": 100}
            ),
        }
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert (
        next(row for row in rows if row.id.endswith("/current-derating/thermal-reference")).status
        == "NOT_APPLICABLE"
    )
