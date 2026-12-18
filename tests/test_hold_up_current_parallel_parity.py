"""Parallel constant-current hold-up agrees across CLI and MCP."""

import asyncio

import pytest

from kicad_tooling.hwrepo.component_charging_models import CapacitorHoldUpEnvelope
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_parallel_current_hold_up_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((0, "PASS"), (0.1, "FAIL")):
            envelope = CapacitorHoldUpEnvelope.model_validate(
                {
                    **hold_up(0.02).model_dump(),
                    "maximum_parallel_current_a": current,
                    "parallel_current_basis": "Synthetic auxiliary current",
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"parallel-current-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/hold-up-duration")).status
                == expected
            )

    asyncio.run(run())
