"""CLI/MCP parity for single-pulse thermal impedance screening."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_transient_thermal import thermal

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_transient_thermal_parity(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        for limit, expected in ((70, "PASS"), (69, "FAIL")):
            spec = requirement()
            bounds = thermal().model_copy(update={"maximum_component_temperature_c": limit})
            entry = spec.requirements[0].model_copy(update={"transient_thermal": bounds})
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, code = await parity.analyze_electrical(f"thermal-{limit}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/transient-thermal")).status
                == expected
            )

    asyncio.run(run())
