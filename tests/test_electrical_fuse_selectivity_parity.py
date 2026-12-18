"""CLI/MCP parity for series-fuse selectivity."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist
from tests.test_fuse_selectivity_curves import _spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_selectivity_parity(parity):
    async def run():
        parity.configured()
        for energy, expected in ((10, "PASS"), (11, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "selectivity": selectivity().model_copy(
                        update={"maximum_downstream_total_a2s": energy}
                    )
                }
            )
            parity.install_netlist_contract(
                selectivity_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"selectivity-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-selectivity-energy")).status
                == expected
            )

    asyncio.run(run())


def test_selectivity_interval_parity(parity):
    async def run():
        parity.configured()
        for end, expected in ((300, "PASS"), (299, "FAIL")):
            spec = _spec(((100, end, 8), (300, 500, 9)), ((100, 500, 11),))
            rating = fuse_rating().model_copy(update={"selectivity": spec})
            parity.install_netlist_contract(
                selectivity_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"selectivity-interval-{end}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-selectivity-curve-coverage")
                ).status
                == expected
            )

    asyncio.run(run())


def test_selectivity_curve_consistency_parity(parity):
    async def run():
        parity.configured()
        for bound, expected in ((10, "PASS"), (10.1, "FAIL")):
            spec = _spec(((100, 500, bound),), ((100, 500, 11),))
            rating = fuse_rating().model_copy(update={"selectivity": spec})
            parity.install_netlist_contract(
                selectivity_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"selectivity-consistency-{bound}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-selectivity-curve-consistency")
                ).status
                == expected
            )

    asyncio.run(run())
