"""Reviewed supply and return contact loops require both native assignments."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_loss import ConnectorContactLossLimit
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_loop_loss import ConnectorLoopLossLimit
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _analysis():
    loss = ConnectorContactLossLimit(
        maximum_resistance_ohms=0.1,
        maximum_drop_v=1.0,
        maximum_power_w=1.0,
        basis="Synthetic end-of-life contact resistance",
    )
    contacts = (
        contact(id="supply").model_copy(update={"loss_limit": loss}),
        contact(
            id="return", pin_number="2", expected_function="GND", expected_net="GND"
        ).model_copy(update={"loss_limit": loss}),
    )
    loop = ConnectorLoopLossLimit(
        supply_contact_id="supply",
        return_contact_id="return",
        maximum_loop_current_a=1.0,
        maximum_loop_drop_v=0.2,
        maximum_loop_power_w=0.2,
        basis="Synthetic simultaneous supply and return current",
    )
    analysis = requirement(contacts=contacts)
    item = type(analysis.requirements[0]).model_validate(
        {
            **analysis.requirements[0].model_dump(),
            "loop_loss_limits": (loop,),
        }
    )
    return analysis.model_copy(update={"requirements": (item,)})


@pytest.mark.parametrize(
    ("fault", "limit", "expected"),
    ((None, 0.2, "PASS"), (None, 0.19, "FAIL"), ("wrong-net", 0.2, "NOT_APPLICABLE")),
)
def test_loop_limits_and_assignment(fault: str | None, limit: float, expected: str) -> None:
    analysis = _analysis()
    item = analysis.requirements[0]
    loop = item.loop_loss_limits[0].model_copy(update={"maximum_loop_drop_v": limit})
    item = item.model_copy(update={"loop_loss_limits": (loop,)})
    analysis = analysis.model_copy(update={"requirements": (item,)})
    rows = connector_contact_rating_checks(analysis, netlist(fault=fault))
    results = {row.id.rsplit("/", 1)[1]: row.status for row in rows if "/loop/" in row.id}
    assert results == {"drop": expected, "power": "NOT_APPLICABLE" if fault else "PASS"}


def test_loop_requires_reviewed_resistance_and_current() -> None:
    item = _analysis().requirements[0]
    loop = item.loop_loss_limits[0].model_copy(update={"maximum_loop_current_a": 2.0})
    with pytest.raises(ValidationError, match="sufficient contact current"):
        type(item).model_validate({**item.model_dump(), "loop_loss_limits": (loop,)})


def test_reversed_loop_is_the_same_physical_pair() -> None:
    item = _analysis().requirements[0]
    loop = item.loop_loss_limits[0]
    reversed_loop = loop.model_copy(
        update={"supply_contact_id": "return", "return_contact_id": "supply"}
    )
    with pytest.raises(ValidationError, match="unique declared contact pairs"):
        type(item).model_validate({**item.model_dump(), "loop_loss_limits": (loop, reversed_loop)})
