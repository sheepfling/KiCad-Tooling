"""Reviewed contact pulse limits distinguish peak, duration and I²t faults."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_pulse import (
    ConnectorContactPulseLimit,
    connector_contact_pulse_checks,
)
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def pulse_limit() -> ConnectorContactPulseLimit:
    return ConnectorContactPulseLimit(
        maximum_pulse_current_a=4,
        maximum_pulse_duration_s=0.01,
        allowable_pulse_current_a=4,
        rated_pulse_duration_s=0.01,
        allowable_i2t_a2s=0.16,
        basis="Synthetic single rectangular pulse rating",
    )


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({}, ("PASS", "PASS", "PASS")),
        ({"allowable_pulse_current_a": 3.9}, ("PASS", "FAIL", "PASS")),
        ({"allowable_i2t_a2s": 0.15}, ("PASS", "PASS", "FAIL")),
        ({"rated_pulse_duration_s": 0.009}, ("FAIL", "NOT_APPLICABLE", "NOT_APPLICABLE")),
    ],
)
def test_pulse_bounds(changes, expected):
    limit = pulse_limit().model_copy(update=changes)
    checks = connector_contact_pulse_checks(limit, "pulse", "J1.1", applicable=True)
    assert tuple(row.status for row in checks) == expected


def test_pulse_requires_native_identity():
    item = contact().model_copy(update={"pulse_limit": pulse_limit()})
    checks = connector_contact_rating_checks(
        requirement(contacts=(item,)), netlist(fault="wrong-net")
    )
    assert all(row.status == "NOT_APPLICABLE" for row in checks if "/pulse/" in row.id)


def test_pulse_rejects_invalid_bounds():
    with pytest.raises(ValidationError):
        ConnectorContactPulseLimit.model_validate(
            {**pulse_limit().model_dump(), "allowable_i2t_a2s": 0}
        )
