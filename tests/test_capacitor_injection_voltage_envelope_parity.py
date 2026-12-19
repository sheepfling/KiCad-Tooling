"""Injection voltage envelope agrees across CLI and MCP."""

import asyncio

import pytest

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_injection_voltage_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((0.01, "PASS"), (0.013, "FAIL")):
            envelope = CapacitorDischargeTime.model_validate(
                {
                    **discharge_envelope().model_dump(),
                    "injection": {"maximum_current_a": current, "basis": "Synthetic injection"},
                }
            )
            spec = requirement(maximum_expected_voltage_v=12)
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, _ = await parity.analyze_electrical(f"injection-voltage-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id.endswith("/discharge-injection-voltage-envelope")
                ).status
                == expected
            )

    asyncio.run(run())
