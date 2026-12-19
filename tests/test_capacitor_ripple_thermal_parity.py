"""CLI and MCP agree on capacitor ripple thermal limits."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_ripple_thermal import thermal_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_ripple_thermal_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for node, expected in ((75, "PASS"), (70, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": thermal_spec(node)}
            )
            report, _, _ = await parity.analyze_electrical(f"ripple-thermal-{expected.lower()}")
            assert (
                next(c for c in report.checks if c.id.endswith("/ripple-spectrum-thermal")).status
                == expected
            )

    asyncio.run(run())
