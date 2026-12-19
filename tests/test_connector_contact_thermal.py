"""Reviewed contact temperature bounds include ambient and resistive heating."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_thermal import (
    ConnectorContactThermalLimit,
    connector_contact_thermal_check,
)
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def thermal_limit() -> ConnectorContactThermalLimit:
    return ConnectorContactThermalLimit(
        maximum_ambient_c=40,
        maximum_contact_temperature_c=60,
        thermal_resistance_c_per_w=50,
        basis="Synthetic installed contact thermal model",
    )


@pytest.mark.parametrize("current,expected", [(2, "PASS"), (2.01, "FAIL")])
def test_contact_temperature_boundary(current, expected):
    result = connector_contact_thermal_check(
        _limit(), thermal_limit(), current, "temperature", "J1.1", applicable=True
    )
    assert result.status == expected


def test_contact_temperature_requires_resistance_and_assignment():
    with pytest.raises(ValidationError, match="requires a reviewed resistance"):
        type(contact()).model_validate({**contact().model_dump(), "thermal_limit": thermal_limit()})
    item = contact().model_copy(update={"loss_limit": _limit(), "thermal_limit": thermal_limit()})
    rows = connector_contact_rating_checks(
        requirement(contacts=(item,)), netlist(fault="wrong-net")
    )
    assert next(row for row in rows if row.id.endswith("/temperature")).status == "NOT_APPLICABLE"
