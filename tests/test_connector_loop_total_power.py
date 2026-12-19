"""Total loop dissipation includes the independently reviewed wiring bound."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_loop_loss import ConnectorTotalLoopPowerBudget
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loop_loss import _analysis  # pyright: ignore[reportPrivateUsage]

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("limit", "fault", "expected"),
    ((0.4, None, "PASS"), (0.39, None, "FAIL"), (0.4, "wrong-net", "NOT_APPLICABLE")),
)
def test_total_loop_power(limit: float, fault: str | None, expected: str) -> None:
    analysis = _analysis()
    connector = analysis.requirements[0]
    budget = ConnectorTotalLoopPowerBudget(
        maximum_total_power_w=limit,
        maximum_external_resistance_ohm=0.2,
        basis="Synthetic wiring and contact dissipation allowance",
    )
    loop = connector.loop_loss_limits[0].model_copy(update={"total_power_budget": budget})
    connector = connector.model_copy(update={"loop_loss_limits": (loop,)})
    analysis = analysis.model_copy(update={"requirements": (connector,)})
    rows = connector_contact_rating_checks(analysis, netlist(fault=fault))
    total = next(row for row in rows if row.id.endswith("/loop/supply/return/total-power"))
    assert total.status == expected
    if fault is None:
        assert total.observed == 0.4
        assert (
            next(row for row in rows if row.id.endswith("/loop/supply/return/power")).status
            == "PASS"
        )
