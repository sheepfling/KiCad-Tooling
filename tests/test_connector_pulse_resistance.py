"""Transient heating uses the larger reviewed resistance bound."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_periodic_thermal import _contact  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_pulse_loss import pulse_loss_limit
from tests.test_connector_pulse_thermal import thermal_budget

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("periodic", (False, True))
def test_transient_resistance_covers_pulse_bound(periodic: bool) -> None:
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
            "pulse_loss_limit": pulse_loss_limit().model_copy(
                update={"maximum_resistance_ohms": 0.2}
            ),
            "pulse_thermal_budget": item.pulse_thermal_budget.model_copy(
                update={"maximum_contact_temperature_c": 80 if periodic else 70}
            ),
        }
    )
    rows = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    suffix = "/periodic-thermal/temperature" if periodic else "/pulse-thermal/temperature"
    result = next(row for row in rows if row.id.endswith(suffix))
    assert result.status == "FAIL"
    assert result.observed == (104 if periodic else 72)


def test_single_pulse_lower_resistance_preserves_dc_bound() -> None:
    from kicad_tooling.hwrepo.connector_pulse_resistance import transient_contact_loss

    assert (
        transient_contact_loss(
            _limit(), pulse_loss_limit().model_copy(update={"maximum_resistance_ohms": 0.05})
        ).maximum_resistance_ohms
        == 0.1
    )
