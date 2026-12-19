"""Reviewed connector loss limits agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_contact_loss_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((1.0, "PASS"), (1.01, "FAIL")):
            item = contact(maximum_expected_current_a=current).model_copy(
                update={"loss_limit": _limit().model_copy(update={"maximum_drop_v": 0.1})}
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"contact-loss-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(row for row in report.checks if row.id.endswith("/resistive-loss"))
            assert check.status == expected

    asyncio.run(run())
