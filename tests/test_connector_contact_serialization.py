"""Optional contact limits preserve existing contract representations."""

import pytest

from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def test_unused_contact_limits_are_omitted():
    data = contact().model_dump(mode="json")
    assert not {
        "loss_limit",
        "thermal_limit",
        "pulse_limit",
        "pulse_loss_limit",
        "repetition_limit",
    }.intersection(data)


def test_configured_contact_limit_survives_round_trip():
    item = contact().model_copy(update={"loss_limit": _limit()})
    data = item.model_dump(mode="json")
    assert data["loss_limit"]["maximum_resistance_ohms"] == 0.1
    assert type(item).model_validate(data) == item
