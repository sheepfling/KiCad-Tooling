"""Hold-up parallel-load bounds agree across electrical CLI and MCP."""

import asyncio

import pytest

from kicad_tooling.hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_parallel_power_hold_up_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for extra, expected in ((0, "PASS"), (2, "FAIL")):
            envelope = CapacitorConstantPowerHoldUp.model_validate(
                {
                    **constant_power(0.0072).model_dump(),
                    "maximum_parallel_power_w": extra,
                    "parallel_power_basis": "Synthetic auxiliary output load",
                    "maximum_series_resistance_ohm": 0,
                    "series_resistance_basis": "Synthetic series bound",
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"constant_power_hold_up": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"parallel-power-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert all(
                next(c for c in report.checks if c.id.endswith("/" + suffix)).status == expected
                for suffix in ("constant-power-hold-up", "constant-power-series-hold-up")
            )

    asyncio.run(run())
