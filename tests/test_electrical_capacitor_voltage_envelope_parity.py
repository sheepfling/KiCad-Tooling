"""CLI and MCP preserve RC voltage-envelope findings."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_rc_voltage_envelope_matches_cli_and_mcp(
    parity: ElectricalParityHarness,
) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for voltage, expected in ((15, "PASS"), (14, "FAIL")):
            spec = requirement(rated_voltage_v=24, maximum_expected_voltage_v=voltage)
            charge = charge_envelope().model_copy(
                update={
                    "maximum_initial_voltage_v": 15,
                    "initial_voltage_basis": "Synthetic precharge",
                }
            )
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"rc-voltage-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1), [
                c for c in report.checks if c.status == "FAIL"
            ]
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/rc-charge-voltage-envelope")
                ).status
                == expected
            )

    asyncio.run(run())
