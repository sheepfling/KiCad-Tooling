"""Loaded charge peak limits agree across CLI and MCP."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_rc_charge_path import charge_path_netlist
from tests.test_capacitor_rc_loaded_stress import loaded_charge
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_loaded_peak_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for load, expected in ((0.1, "PASS"), (0.11, "FAIL")):
            spec = requirement()
            entry = spec.requirements[0].model_copy(
                update={"rc_charge": loaded_charge(maximum_parallel_load_a=load)}
            )
            parity.install_netlist_contract(
                charge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, _ = await parity.analyze_electrical(f"loaded-peak-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/rc-loaded-charge-peak-power")
                ).status
                == expected
            )

    asyncio.run(run())
