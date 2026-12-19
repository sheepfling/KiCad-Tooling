"""CLI and MCP agree on reviewed capacitor endurance."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_endurance import endurance_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_endurance_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for hours, expected in ((1000, "PASS"), (1001, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": endurance_spec(hours=hours)}
            )
            report, _, _ = await parity.analyze_electrical(f"endurance-{expected.lower()}")
            assert (
                next(c for c in report.checks if c.id.endswith("/endurance-service-hours")).status
                == expected
            )

    asyncio.run(run())
