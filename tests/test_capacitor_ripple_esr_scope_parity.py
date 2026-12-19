"""CLI and MCP agree on ESR temperature scope."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_ripple_thermal import thermal_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_esr_scope_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for upper, expected in ((80, "PASS"), (70, "FAIL")):
            spec = thermal_spec(75)
            entry = spec.requirements[0].model_dump()
            entry["ripple_spectrum"]["thermal"]["esr_temperature_scope"] = {
                "minimum_ambient_c": 50,
                "minimum_esr_c": 40,
                "maximum_esr_c": upper,
                "basis": "Synthetic characterization",
            }
            spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
            parity.install_netlist_contract(netlist(), {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"esr-scope-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/ripple-esr-temperature-scope")
                ).status
                == expected
            )

    asyncio.run(run())
