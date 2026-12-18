"""Loaded RC charge timing agrees across CLI and MCP."""

import asyncio

import pytest

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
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


def test_loaded_charge_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((0, "PASS"), (0.02, "FAIL")):
            envelope = CapacitorRcCharge.model_validate(
                {
                    **charge_envelope().model_dump(),
                    "maximum_parallel_load_a": current,
                    "parallel_load_basis": "Synthetic concurrent load",
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"loaded-charge-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-time")).status
                == expected
            )

    asyncio.run(run())
