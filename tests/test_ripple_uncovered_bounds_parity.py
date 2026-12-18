"""Incomplete ripple inventories withhold aggregate results on both surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_ripple_spectrum import _current_spectrum_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_ripple_coverage_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for frequency, status in ((100, "PASS"), (500, "NOT_APPLICABLE")):
            spec = _current_spectrum_spec(3)
            entry = spec.requirements[0].model_dump()
            entry["ripple_spectrum"].update(
                required_frequency_hz=(frequency,), frequency_inventory_basis="Synthetic inventory"
            )
            spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
            parity.install_netlist_contract(netlist(), {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"ripple-coverage-{frequency}")
            assert all(
                next(c for c in report.checks if c.id.endswith("/" + suffix)).status == status
                for suffix in ("ripple-spectrum-loss", "ripple-spectrum-current")
            )

    asyncio.run(run())
