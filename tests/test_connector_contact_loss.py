"""Per-contact resistive losses use reviewed bounds and verified assignments."""

import math

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_loss import (
    ConnectorContactLossLimit,
    connector_contact_loss_check,
)
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _limit() -> ConnectorContactLossLimit:
    return ConnectorContactLossLimit(
        maximum_resistance_ohms=0.1,
        maximum_drop_v=0.2,
        maximum_power_w=0.4,
        basis="Synthetic end-of-life contact bound and reviewed allowances",
    )


@pytest.mark.parametrize("current,status", [(2.0, "PASS"), (math.nextafter(2.0, math.inf), "FAIL")])
def test_loss_inclusive_boundary(current, status):
    assert connector_contact_loss_check(_limit(), current, "loss", "J1.1").status == status


@pytest.mark.parametrize(
    "drop,power,expected",
    [(0.09, 1, "voltage drop"), (1, 0.09, "dissipation")],
)
def test_loss_reports_each_independent_limit(drop, power, expected):
    limit = _limit().model_copy(update={"maximum_drop_v": drop, "maximum_power_w": power})
    result = connector_contact_loss_check(limit, 1, "loss", "J1.1")
    assert result.status == "FAIL"
    assert expected in result.detail


@pytest.mark.parametrize("fault", [None, "wrong-net", "wrong-part-id", "dnp"])
def test_loss_requires_verified_contact(fault):
    item = contact().model_copy(update={"loss_limit": _limit()})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist(fault=fault))
    result = next(check for check in checks if check.id.endswith("/resistive-loss"))
    assert result.status == ("PASS" if fault is None else "NOT_APPLICABLE")


def test_loss_rejects_invalid_bound():
    with pytest.raises(ValidationError):
        ConnectorContactLossLimit.model_validate(
            {**_limit().model_dump(), "maximum_resistance_ohms": 0}
        )


def test_extreme_loss_remains_a_reportable_failure():
    result = connector_contact_loss_check(_limit(), 1e308, "loss", "J1.1")
    assert result.status == "FAIL"
    assert "above report range" in result.detail
