"""Hold-up load-path results agree across CLI and MCP."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_discharge_injection_source import source_observation
from tests.test_capacitor_hold_up_load_path import load_endpoint, return_endpoint
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_hold_up_load_path_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        endpoint = load_endpoint()
        spec = requirement()
        entry = spec.requirements[0].model_copy(
            update={
                "hold_up_envelope": hold_up(0.02).model_copy(
                    update={"load_endpoint": endpoint, "return_endpoint": return_endpoint()}
                ),
                "constant_power_hold_up": constant_power(0.0072).model_copy(
                    update={"load_endpoint": endpoint}
                ),
            }
        )
        observed = source_observation()
        for fault, expected in ((False, "PASS"), (True, "FAIL")):
            native = observed.model_copy(update={"dnp_components": ("J1",)}) if fault else observed
            parity.install_netlist_contract(
                native,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, _ = await parity.analyze_electrical(f"hold-up-load-{expected.lower()}")
            for name in ("hold-up-load-path", "constant-power-load-path"):
                assert (
                    next(c for c in report.checks if c.id.endswith("/" + name)).status == expected
                )

    asyncio.run(run())
