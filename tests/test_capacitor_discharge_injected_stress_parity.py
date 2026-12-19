"""Injected discharge peak checks agree across CLI and MCP."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_discharge_injected_stress import injected_envelope
from tests.test_capacitor_discharge_path import discharge_path_netlist
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_injected_discharge_peak_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((0.001, "PASS"), (0.03, "FAIL")):
            spec = requirement()
            entry = spec.requirements[0].model_copy(
                update={"discharge_time": injected_envelope(current)}
            )
            parity.install_netlist_contract(
                discharge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, _ = await parity.analyze_electrical(f"injected-discharge-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/discharge-injected-peak-power")
                ).status
                == expected
            )

    asyncio.run(run())
