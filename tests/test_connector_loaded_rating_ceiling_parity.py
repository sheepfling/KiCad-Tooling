"""Thermal rating ceiling checks agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loaded_contacts import configured, population

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_loaded_rating_ceiling_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for allowance, expected in ((3, "PASS"), (3.01, "FAIL")):
            spec = configured(population(((0, 50, allowance),)))
            parity.install_netlist_contract(netlist(), {"connector_contact_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"thermal-ceiling-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rating-ceiling")).status
                == expected
            )

    asyncio.run(run())
