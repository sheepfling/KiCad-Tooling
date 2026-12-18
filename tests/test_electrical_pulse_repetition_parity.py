"""CLI/MCP parity for repetitive pulse scope."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_repetition import repetition_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_pulse_repetition_parity(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        for period, expected in ((0.02, "PASS"), (0.021, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_power_ratings": repetition_spec(period)}
            )
            cli, mcp, code = await parity.analyze_electrical(f"pulse-repetition-{expected.lower()}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/pulse-repetition")).status == expected
            )

    asyncio.run(run())
