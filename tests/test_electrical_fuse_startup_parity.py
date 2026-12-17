"""CLI/MCP parity for fuse startup pulse review."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_startup_parity(parity):
    async def run():
        parity.configured()
        for energy, expected in ((9, "PASS"), (10, "FAIL")):
            rating = fuse_rating().model_copy(
                update={"startup": startup().model_copy(update={"maximum_pulse_a2s": energy})}
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-startup-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-startup-pre-arcing")).status
                == expected
            )

    asyncio.run(run())
