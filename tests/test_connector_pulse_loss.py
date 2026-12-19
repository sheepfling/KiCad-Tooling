"""Transient contact drop and energy have independent reviewed bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_pulse_loss import (
    ConnectorPulseLossLimit,
    connector_pulse_loss_checks,
)
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def pulse_loss_limit() -> ConnectorPulseLossLimit:
    return ConnectorPulseLossLimit(
        maximum_resistance_ohms=0.1,
        maximum_drop_v=0.4,
        maximum_energy_j=0.016,
        basis="Synthetic end-of-life pulse resistance and allowances",
    )


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({}, ("PASS", "PASS")),
        ({"maximum_drop_v": 0.39}, ("FAIL", "PASS")),
        ({"maximum_energy_j": 0.015}, ("PASS", "FAIL")),
    ],
)
def test_pulse_loss_bounds(changes, expected):
    limit = pulse_loss_limit().model_copy(update=changes)
    checks = connector_pulse_loss_checks(limit, 4, 0.01, "loss", "J1.1", applicable=True)
    assert tuple(check.status for check in checks) == expected


def test_pulse_loss_requires_pulse_and_native_assignment():
    with pytest.raises(ValidationError, match="requires a reviewed pulse"):
        type(contact()).model_validate(
            {**contact().model_dump(), "pulse_loss_limit": pulse_loss_limit()}
        )
    item = contact().model_copy(
        update={"pulse_limit": pulse_limit(), "pulse_loss_limit": pulse_loss_limit()}
    )
    checks = connector_contact_rating_checks(
        requirement(contacts=(item,)), netlist(fault="wrong-net")
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/pulse-loss/" in c.id)


def test_pulse_loss_requires_valid_duration():
    item = contact().model_copy(
        update={
            "pulse_limit": pulse_limit().model_copy(update={"rated_pulse_duration_s": 0.009}),
            "pulse_loss_limit": pulse_loss_limit(),
        }
    )
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/pulse-loss/" in c.id)
