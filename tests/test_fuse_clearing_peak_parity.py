"""CLI and MCP agree on piecewise fuse peak coverage."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_fuse_clearing_peak import peak_clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_peak_curve_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for gap, expected in ((False, "PASS"), (True, "FAIL")):
            spec = fuse_spec(fuse_rating().model_copy(update={"clearing": peak_clearing(gap=gap)}))
            parity.install_netlist_contract(fuse_netlist(), {"component_power_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"fuse-peak-coverage-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-clearing-peak-coverage")
                ).status
                == expected
            )

    asyncio.run(run())
