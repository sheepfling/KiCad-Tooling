"""CLI and MCP agree on cross-contract fuse clearing consistency."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_selectivity_clearing_parity(parity):
    async def run():
        parity.configured()
        for energy, expected in ((20, "PASS"), (19, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "clearing": clearing(),
                    "selectivity": selectivity().model_copy(
                        update={
                            "maximum_downstream_total_a2s": energy,
                            "minimum_upstream_pre_arcing_a2s": 21,
                        }
                    ),
                }
            )
            parity.install_netlist_contract(
                selectivity_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"selectivity-clearing-{energy}")
            check = next(
                c for c in report.checks if c.id.endswith("/fuse-selectivity-clearing-consistency")
            )
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)

    asyncio.run(run())
