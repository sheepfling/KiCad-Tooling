"""CLI/MCP parity for reviewed resistor voltage and power limits."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_resistor_voltage import voltage

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_resistor_voltage_parity(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        for limit, expected in ((2, "PASS"), (1.9, "FAIL")):
            spec = requirement()
            bounds = voltage().model_copy(update={"allowable_peak_working_voltage_v": limit})
            entry = spec.requirements[0].model_copy(update={"resistor_voltage": bounds})
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, code = await parity.analyze_electrical(f"resistor-voltage-{expected.lower()}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/resistor-working-voltage")).status
                == expected
            )

    asyncio.run(run())
