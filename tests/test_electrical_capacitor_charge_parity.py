"""CLI and MCP agree on reviewed capacitor charge limits."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_capacitor_stored_charge import charge_limit
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_stored_charge_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        for allowance, expected in ((0.01, "PASS"), (0.0099, "FAIL")):
            spec = requirement(maximum_expected_voltage_v=10)
            entry = spec.requirements[0].model_copy(
                update={"stored_charge_limit": charge_limit(allowance)}
            )
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"stored-charge-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/stored-charge")).status == expected
            )

    asyncio.run(run())
