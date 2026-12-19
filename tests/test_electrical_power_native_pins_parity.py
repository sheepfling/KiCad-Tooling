"""CLI and MCP reject inconsistent native power-rating pin evidence."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_power_native_pin_reliability_parity(parity):
    async def run():
        parity.configured()
        for types, expected in (({}, "PASS"), ({"F1.1": "no_connect"}, "FAIL")):
            observed = fuse_netlist().model_copy(update={"pin_electrical_types": types})
            parity.install_netlist_contract(
                observed, {"component_power_ratings": fuse_spec(fuse_rating())}
            )
            report, _, code = await parity.analyze_electrical(f"power-native-pin-{expected}")
            assert code == (0 if expected == "PASS" else 1)
            if expected == "PASS":
                assert next(c for c in report.checks if c.id.endswith("/pin-1")).status == "PASS"
                assert (
                    next(c for c in report.checks if c.id.endswith("/utilization")).status == "PASS"
                )
            else:
                # The native XML reader rejects a no-connect pin assigned to a net.
                assert report.status == "FAIL"
                assert not any(
                    c.id.endswith("/utilization") and c.status == "PASS" for c in report.checks
                )

    asyncio.run(run())
