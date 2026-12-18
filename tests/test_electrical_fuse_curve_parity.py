"""CLI and MCP agree on reviewed fuse curve and conductor checks."""

import asyncio

import pytest

from kicad_tooling.hwrepo.fuse_clearing_models import FuseConductorWithstand
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_clearing import clearing
from tests.test_fuse_clearing_curve import interval
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_curve_and_conductor_parity(parity):
    async def run():
        parity.configured()
        for boundary, expected in ((300, "PASS"), (301, "FAIL")):
            coordination = clearing().model_copy(
                update={
                    "curve_intervals": (interval(100, 300), interval(boundary, 500)),
                    "conductor_withstand": FuseConductorWithstand(
                        minimum_cross_section_mm2=1,
                        minimum_k_a_sqrt_s_per_mm2=5,
                        basis="Synthetic conductor",
                    ),
                }
            )
            rating = fuse_rating().model_copy(update={"clearing": coordination})
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-curve-{boundary}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-clearing-curve-coverage")
                ).status
                == expected
            )
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-conductor-withstand")).status
                == "PASS"
            )

    asyncio.run(run())
