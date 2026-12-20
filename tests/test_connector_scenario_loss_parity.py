"""CLI and MCP report the same reviewed fault-state contact loss."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import netlist, requirement
from tests.test_connector_open_contact_checks import scenario
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_scenario_contact_loss_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for drop, expected in ((0.08, "PASS"), (0.079, "FAIL")):
            entry = _requirement(0.8)
            second = entry.contacts[1].model_copy(
                update={"loss_limit": _limit().model_copy(update={"maximum_drop_v": drop})}
            )
            group = entry.current_groups[0].model_copy(
                update={"open_contact_scenarios": (scenario("a", "b", 0.8),)}
            )
            entry = entry.model_copy(
                update={"contacts": (entry.contacts[0], second), "current_groups": (group,)}
            )
            spec = requirement().model_copy(update={"requirements": (entry,)})
            source = netlist().model_copy(
                update={
                    "nets": {"VBUS": ("J1.1", "J1.2")},
                    "pin_functions": {"J1.1": "VBUS", "J1.2": "VBUS"},
                }
            )
            parity.install_netlist_contract(source, {"connector_contact_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"scenario-loss-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/open-a/contact-b/resistive-loss")
                ).status
                == expected
            )

    asyncio.run(run())
