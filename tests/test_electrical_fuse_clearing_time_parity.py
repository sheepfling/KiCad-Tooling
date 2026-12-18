"""CLI/MCP parity for fuse clearing time."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_clearing_time import clearing_time
from tests.test_fuse_clearing_time_curve import time_curve
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_clearing_time_parity(parity):
    async def run():
        parity.configured()
        for duration, expected in ((0.1, "PASS"), (0.101, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "clearing_time": clearing_time().model_copy(
                        update={"maximum_total_clearing_time_s": duration}
                    )
                }
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"clearing-time-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-clearing-time")).status
                == expected
            )

    asyncio.run(run())


def test_clearing_time_curve_parity(parity):
    async def run():
        parity.configured()
        for end, expected in ((300, "PASS"), (299, "FAIL")):
            rating = fuse_rating().model_copy(
                update={"clearing_time": time_curve(((100, end, 0.1), (300, 500, 0.09)))}
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"clearing-curve-{end}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-clearing-time-curve-coverage")
                ).status
                == expected
            )

    asyncio.run(run())
