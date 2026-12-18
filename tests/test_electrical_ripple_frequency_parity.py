"""CLI and MCP agree on required capacitor ripple frequencies."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_capacitor_ripple_frequency_coverage import frequency_spec
from tests.test_capacitor_ripple_frequency_ranges import range_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_frequency_coverage_parity(parity):
    async def run():
        parity.configured()
        for frequencies, expected in (((100, 1000), "PASS"), ((500,), "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": frequency_spec(frequencies)}
            )
            cli, mcp, code = await parity.analyze_electrical(f"ripple-frequency-{expected.lower()}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/ripple-frequency-coverage")).status
                == expected
            )

    asyncio.run(run())


def test_frequency_range_parity(parity):
    async def run():
        parity.configured()
        for high, expected in ((200, "PASS"), (201, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": range_spec(100, high)}
            )
            cli, mcp, _ = await parity.analyze_electrical(f"ripple-range-{expected.lower()}")
            assert cli.checks == mcp.checks
            assert (
                next(c for c in cli.checks if c.id.endswith("/ripple-frequency-coverage")).status
                == expected
            )

    asyncio.run(run())
