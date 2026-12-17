"""CLI/MCP parity for upstream fuse bypass screening."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_bypass import bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity
from tests.test_fuse_upstream_bypass import upstream_bypass_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_upstream_bypass_parity(parity):
    async def run():
        parity.configured()
        for fitted, expected in ((False, "PASS"), (True, "FAIL")):
            observed = upstream_bypass_netlist()
            if not fitted:
                observed = observed.model_copy(update={"dnp_components": ("R1",)})
            rating = fuse_rating().model_copy(
                update={"selectivity": selectivity(), "bypass": bypass_screen()}
            )
            parity.install_netlist_contract(
                observed, {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"upstream-bypass-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/upstream-fuse-resistive-bypass")
                ).status
                == expected
            )

    asyncio.run(run())


def test_incomplete_upstream_bypass_parity(parity):
    async def run():
        parity.configured()
        observed = upstream_bypass_netlist().model_copy(
            update={
                "nets": {
                    "SOURCE": ("F2.1", "R1.1"),
                    "VIN": ("F2.2", "F1.1"),
                    "FUSED": ("F1.2",),
                }
            }
        )
        rating = fuse_rating().model_copy(
            update={"selectivity": selectivity(), "bypass": bypass_screen()}
        )
        parity.install_netlist_contract(observed, {"component_power_ratings": fuse_spec(rating)})
        report, _, code = await parity.analyze_electrical("upstream-bypass-incomplete")
        check = next(c for c in report.checks if c.id.endswith("/upstream-fuse-resistive-bypass"))
        assert code == 1
        assert report.status == "FAIL"
        assert check.status == "NOT_RUN"
        assert "R1" in check.detail

    asyncio.run(run())
