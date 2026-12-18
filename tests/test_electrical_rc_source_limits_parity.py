"""Verify RC source delivery limits through CLI and MCP."""

import asyncio

import pytest

from kicad_tooling.hwrepo.capacitor_rc_source_limits import CapacitorChargeSourceLimits
from tests.electrical_parity_support import parity_harness  # noqa: F401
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


def test_rc_source_limits_parity(parity):
    async def run():
        parity.configured()
        for limit, expected in ((0.144, "PASS"), (0.143, "FAIL")):
            charge = charge_envelope().model_copy(
                update={
                    "source_limits": CapacitorChargeSourceLimits(
                        maximum_delivered_energy_j=limit, energy_basis="Synthetic source budget"
                    )
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"source-energy-{limit}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-source-delivery-energy")).status
                == expected
            )

    asyncio.run(run())


def test_rc_returned_source_parity(parity):
    async def run():
        parity.configured()
        for limit, expected in ((0.121, "PASS"), (0.120, "FAIL")):
            charge = charge_envelope().model_copy(
                update={
                    "maximum_initial_voltage_v": 22,
                    "initial_voltage_basis": "Synthetic precharge",
                    "source_limits": CapacitorChargeSourceLimits(
                        maximum_returned_energy_j=limit,
                        returned_energy_basis="Synthetic source sink",
                    ),
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            cli, mcp, _ = await parity.analyze_electrical(f"returned-energy-{limit}")
            assert cli.checks == mcp.checks
            assert (
                next(c for c in cli.checks if c.id.endswith("/rc-source-returned-energy")).status
                == expected
            )

    asyncio.run(run())
