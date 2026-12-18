"""CLI and MCP expose the same persistent-injection discharge result."""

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


def test_discharge_injection_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((0.0005, "PASS"), (0.001, "FAIL")):
            spec = requirement()
            envelope = CapacitorDischargeTime.model_validate(
                {
                    **discharge_envelope().model_dump(),
                    "injection": {"maximum_current_a": current, "basis": "Synthetic backfeed"},
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-injection-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-time")).status
                == expected
            )

    asyncio.run(run())
