"""CLI/MCP parity for linked transient initial temperature."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_component_power_ratings import netlist
from tests.test_component_transient_initial import linked_requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_transient_initial_temperature_parity(parity):
    async def run():
        parity.configured()
        for initial, expected in ((50, "PASS"), (49.99, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_power_ratings": linked_requirement(initial)}
            )
            report, _, code = await parity.analyze_electrical(f"transient-initial-{initial}")
            row = next(c for c in report.checks if c.id.endswith("/transient-initial-temperature"))
            assert row.status == expected
            assert code == (0 if expected == "PASS" else 1)

    asyncio.run(run())
