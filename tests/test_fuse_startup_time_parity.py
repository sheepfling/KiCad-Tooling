"""Startup time-current checks agree across electrical interfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup
from tests.test_fuse_startup_time import time_curve

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_startup_time_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for minimum, expected in ((0.02, "PASS"), (0.01, "FAIL")):
            pulse = startup().model_copy(update={"time_curve": time_curve(minimum=minimum)})
            spec = fuse_spec(fuse_rating().model_copy(update={"startup": pulse}))
            parity.install_netlist_contract(fuse_netlist(), {"component_power_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"startup-time-{expected.lower()}")
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-startup-time-margin")).status
                == expected
            )

    asyncio.run(run())
