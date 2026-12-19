"""Connector loop loss uses the same reviewed contract on both surfaces."""

import asyncio

import pytest

from kicad_tooling.hwrepo.connector_loop_loss import (
    ConnectorLoopVoltageBudget,
    ConnectorTotalLoopPowerBudget,
)
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loop_loss import _analysis  # pyright: ignore[reportPrivateUsage]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_connector_loop_loss_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for limit, expected in ((0.2, "PASS"), (0.19, "FAIL")):
            analysis = _analysis()
            connector = analysis.requirements[0]
            loop = connector.loop_loss_limits[0].model_copy(
                update={
                    "maximum_loop_drop_v": limit,
                    "total_power_budget": ConnectorTotalLoopPowerBudget(
                        maximum_total_power_w=0.4 if expected == "PASS" else 0.39,
                        maximum_external_resistance_ohm=0.2,
                        basis="Synthetic total-loop budget",
                    ),
                    "voltage_budget": ConnectorLoopVoltageBudget(
                        minimum_source_voltage_v=5.0,
                        minimum_load_voltage_v=4.8 if expected == "PASS" else 4.81,
                        basis="Synthetic terminal voltage budget",
                    ),
                }
            )
            connector = connector.model_copy(update={"loop_loss_limits": (loop,)})
            analysis = analysis.model_copy(update={"requirements": (connector,)})
            parity.install_netlist_contract(netlist(), {"connector_contact_ratings": analysis})
            report, _, code = await parity.analyze_electrical(f"connector-loop-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(
                row for row in report.checks if row.id.endswith("/loop/supply/return/drop")
            )
            assert check.status == expected
            voltage = next(
                row for row in report.checks if row.id.endswith("/loop/supply/return/load-voltage")
            )
            assert voltage.status == expected
            total = next(
                row for row in report.checks if row.id.endswith("/loop/supply/return/total-power")
            )
            assert total.status == expected

    asyncio.run(run())
