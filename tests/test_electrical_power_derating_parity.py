"""Reviewed power derating is consistent across electrical interfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_component_derating_thermal_link import linked_spec
from tests.test_component_power_derating import curve
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_power_derating_cli_mcp(parity: ElectricalParityHarness) -> None:
    async def run():
        parity.configured()
        for temperature, expected in ((75, "PASS"), (100, "FAIL")):
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"power_derating": curve(temperature)})
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, code = await parity.analyze_electrical(f"power-derating-{temperature}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/derating-power")).status == expected
            )
        for temperature, expected in ((60, "PASS"), (59.99, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_power_ratings": linked_spec(temperature, "component")}
            )
            cli, mcp, code = await parity.analyze_electrical(f"thermal-link-{temperature}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/derating-thermal-reference")).status
                == expected
            )

    asyncio.run(run())
