"""CLI and MCP agree on signed capacitor ripple stress."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_ripple_voltage import voltage_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_ripple_voltage_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for negative, expected in ((1, "PASS"), (1.01, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": voltage_spec(1, negative)}
            )
            report, _, _ = await parity.analyze_electrical(f"ripple-voltage-{expected.lower()}")
            assert (
                next(c for c in report.checks if c.id.endswith("/ripple-reverse-envelope")).status
                == expected
            )

    asyncio.run(run())
