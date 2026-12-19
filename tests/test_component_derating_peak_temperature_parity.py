"""Peak-temperature derating agrees across CLI and MCP."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_component_derating_peak_temperature import peak_spec
from tests.test_component_power_ratings import netlist
from tests.test_component_transient_thermal import thermal

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_peak_derating_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for temperature, expected in ((70, "PASS"), (69.99, "FAIL")):
            spec = peak_spec(temperature)
            entry = spec.requirements[0].model_copy(update={"transient_thermal": thermal()})
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, _ = await parity.analyze_electrical(f"peak-derating-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/derating-thermal-reference")
                ).status
                == expected
            )

    asyncio.run(run())
