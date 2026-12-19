"""CLI and MCP agree on reviewed fuse startup bursts."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup
from tests.test_fuse_startup_burst import burst

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_startup_burst_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for limit, expected in ((10, "PASS"), (3, "FAIL")):
            pulse = startup().model_copy(
                update={
                    "maximum_pulse_a2s": 1,
                    "burst": burst().model_copy(update={"minimum_burst_pre_arcing_a2s": limit}),
                }
            )
            spec = fuse_spec(fuse_rating().model_copy(update={"startup": pulse}))
            parity.install_netlist_contract(fuse_netlist(), {"component_power_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"startup-burst-{expected.lower()}")
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-startup-burst-energy")).status
                == expected
            )

    asyncio.run(run())
