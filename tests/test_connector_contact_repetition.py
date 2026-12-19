"""Periodic contact heating uses reviewed duty and idle bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_repetition import (
    ConnectorContactRepetitionLimit,
    connector_contact_repetition_checks,
)
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def repetition_limit() -> ConnectorContactRepetitionLimit:
    return ConnectorContactRepetitionLimit(
        minimum_period_s=0.04,
        rated_minimum_period_s=0.02,
        maximum_idle_current_a=0,
        allowable_rms_current_a=2,
        basis="Synthetic reviewed rectangular pulse train",
    )


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({}, ("PASS", "PASS")),
        ({"allowable_rms_current_a": 1.99}, ("PASS", "FAIL")),
        ({"minimum_period_s": 0.019}, ("FAIL", "NOT_APPLICABLE")),
        ({"maximum_idle_current_a": 3}, ("PASS", "FAIL")),
        ({"minimum_period_s": 0.001}, ("FAIL", "NOT_APPLICABLE")),
    ],
)
def test_periodic_bounds(changes, expected):
    limit = repetition_limit().model_copy(update=changes)
    rows = connector_contact_repetition_checks(
        pulse_limit(), limit, "repetition", "J1.1", applicable=True
    )
    assert tuple(row.status for row in rows) == expected


def test_repetition_requires_pulse_and_verified_identity():
    with pytest.raises(ValidationError, match="requires a reviewed pulse"):
        type(contact()).model_validate(
            {**contact().model_dump(), "repetition_limit": repetition_limit()}
        )
    item = contact().model_copy(
        update={"pulse_limit": pulse_limit(), "repetition_limit": repetition_limit()}
    )
    rows = connector_contact_rating_checks(
        requirement(contacts=(item,)), netlist(fault="wrong-net")
    )
    assert all(row.status == "NOT_APPLICABLE" for row in rows if "/repetition/" in row.id)
