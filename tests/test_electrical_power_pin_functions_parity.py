"""CLI/MCP parity for reviewed power terminal functions."""

import asyncio

import pytest

from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_power_pin_function_parity(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        spec = requirement()
        entry = spec.requirements[0].model_copy(update={"expected_pin_functions": ("A", "B")})
        for functions, expected in ((("A", "B"), "PASS"), (("B", "A"), "FAIL")):
            observed = netlist().model_copy(
                update={"pin_functions": dict(zip(("R1.1", "R1.2"), functions, strict=True))}
            )
            parity.install_netlist_contract(
                observed,
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, code = await parity.analyze_electrical(
                f"power-pin-function-{expected.lower()}"
            )
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/pin-1-function")).status == expected
            )

    asyncio.run(run())


def test_power_pin_type_parity(parity: ElectricalParityHarness) -> None:
    async def run() -> None:
        parity.configured()
        spec = requirement()
        entry = spec.requirements[0].model_copy(
            update={"expected_pin_electrical_types": ("passive", "passive")}
        )
        for kind, expected in (("passive", "PASS"), ("output", "FAIL")):
            observed = netlist().model_copy(
                update={"pin_electrical_types": {"R1.1": kind, "R1.2": "passive"}}
            )
            parity.install_netlist_contract(
                observed,
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, code = await parity.analyze_electrical(f"power-pin-type-{expected.lower()}")
            assert cli.checks == mcp.checks
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in cli.checks if c.id.endswith("/pin-1-electrical-type")).status
                == expected
            )

    asyncio.run(run())
