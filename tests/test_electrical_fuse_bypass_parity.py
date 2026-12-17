"""CLI/MCP parity for fuse bypass screening."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_bypass import bypass_netlist, bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_bypass_parity(parity):
    async def run():
        parity.configured()
        for parts, expected in ((1, "PASS"), (2, "FAIL")):
            rating = fuse_rating().model_copy(update={"bypass": bypass_screen(parts)})
            parity.install_netlist_contract(
                bypass_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-bypass-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
                == expected
            )

    asyncio.run(run())


def test_unknown_bypass_matches_cli_and_mcp(parity):
    from tests.test_fuse_bypass_unknown import unknown_resistor

    async def run():
        parity.configured()
        observed = unknown_resistor(bypass_netlist(), "R1")
        rating = fuse_rating().model_copy(update={"bypass": bypass_screen(2)})
        parity.install_netlist_contract(observed, {"component_power_ratings": fuse_spec(rating)})
        report, _, code = await parity.analyze_electrical("fuse-bypass-unknown")
        assert code == 1
        assert report.status == "FAIL"
        assert (
            next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
            == "NOT_RUN"
        )

    asyncio.run(run())


def test_decimal_bypass_matches_cli_and_mcp(parity):
    async def run():
        parity.configured()
        for value, expected in (("0.2", "FAIL"), ("0.20000000000000000001", "PASS")):
            observed = bypass_netlist()
            r1 = observed.components["R1"].model_copy(update={"value": value})
            observed = observed.model_copy(update={"components": {**observed.components, "R1": r1}})
            rating = fuse_rating().model_copy(update={"bypass": bypass_screen(2)})
            parity.install_netlist_contract(
                observed, {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"decimal-bypass-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
                == expected
            )

    asyncio.run(run())


def test_parallel_fuse_bypass_parity(parity) -> None:
    from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
    from tests.test_fuse_bypass import bypass_netlist
    from tests.test_fuse_interrupting import fuse_rating, fuse_spec

    async def run() -> None:
        parity.configured()
        observed = bypass_netlist()
        observed = observed.model_copy(
            update={
                "components": {
                    **observed.components,
                    "R1": observed.components["R1"].model_copy(update={"value": "0.8"}),
                    "R2": observed.components["R2"].model_copy(update={"value": "0.8"}),
                },
                "nets": {"VIN": ("F1.1", "R1.1", "R2.1"), "FUSED": ("F1.2", "R1.2", "R2.2")},
            }
        )
        rating = fuse_rating().model_copy(
            update={
                "bypass": FuseBypassScreen(
                    maximum_resistance_ohm=0.5,
                    basis="Synthetic",
                    include_parallel_direct=True,
                )
            }
        )
        parity.install_netlist_contract(observed, {"component_power_ratings": fuse_spec(rating)})
        report, _, code = await parity.analyze_electrical("parallel-fuse")
        assert code == 1
        assert (
            next(
                item for item in report.checks if item.id.endswith("/fuse-resistive-bypass")
            ).status
            == "FAIL"
        )

    asyncio.run(run())
