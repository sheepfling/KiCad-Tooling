"""CLI/MCP parity for fuse bypass screening."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_bypass import bypass_netlist, bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_bypass_parity(parity):
    async def run():
        parity.configured()
        for parts, expected in ((1, "PASS"), (2, "FAIL")):
            rating = fuse_rating().model_copy(update={"bypass": bypass_screen(parts)})
            parity.install_netlist_contract(
                bypass_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-bypass-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
                == expected
            )

    asyncio.run(run())


def test_unknown_bypass_matches_cli_and_mcp(parity):
    from tests.test_fuse_bypass_unknown import unknown_resistor

    async def run():
        parity.configured()
        observed = unknown_resistor(bypass_netlist(), "R1")
        rating = fuse_rating().model_copy(update={"bypass": bypass_screen(2)})
        parity.install_netlist_contract(observed, {"component_power_ratings": fuse_spec(rating)})
        report, _, code = await parity.analyze_electrical("fuse-bypass-unknown")
        assert code == 1
        assert report.status == "FAIL"
        assert (
            next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
            == "NOT_RUN"
        )

    asyncio.run(run())
