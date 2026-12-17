"""CLI and MCP agree on reviewed individual resistor tolerance bounds."""

import asyncio

import pytest

from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_bypass import bypass_netlist
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_parallel_tolerance_matches_cli_and_mcp(parity) -> None:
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
        for fraction, expected in ((0, "PASS"), (0.1, "FAIL")):
            screen = FuseBypassScreen(
                maximum_parts=2,
                maximum_resistance_ohm=0.38,
                basis="Synthetic",
                include_parallel_chains=True,
                resistor_tolerances=tuple(
                    ResistorTolerance(reference=ref, fraction=fraction, basis="Synthetic")
                    for ref in ("R1", "R2")
                ),
            )
            rating = fuse_rating().model_copy(update={"bypass": screen})
            parity.install_netlist_contract(
                observed, {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(
                f"parallel-tolerance-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-resistive-bypass")).status
                == expected
            )

    asyncio.run(run())
