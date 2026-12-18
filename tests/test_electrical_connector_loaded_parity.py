"""CLI and MCP agree on reviewed connector thermal populations."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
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


def test_loaded_contact_parity(parity):
    async def run():
        parity.configured()
        for limit, expected in ((1.0, "PASS"), (0.9, "FAIL")):
            spec = configured(population(((0, 50, limit),)))
            parity.install_netlist_contract(netlist(), {"connector_contact_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"loaded-contact-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/loaded-operating/current")).status
                == expected
            )

    asyncio.run(run())
