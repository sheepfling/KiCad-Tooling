"""CLI/MCP parity for fuse clearing coordination."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_clearing_parity(parity):
    async def run():
        parity.configured()
        for energy, expected in ((20, "PASS"), (21, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "clearing": clearing().model_copy(update={"maximum_total_clearing_a2s": energy})
                }
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-clearing-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-clearing-withstand")).status
                == expected
            )

    asyncio.run(run())
