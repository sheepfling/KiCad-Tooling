"""CLI/MCP parity for ideal RC charging."""

import asyncio

import pytest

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


def test_rc_charge_matches_cli_and_mcp(parity):
    async def run():
        parity.configured()
        for limit, expected in ((0.4, "PASS"), (0.3, "FAIL")):
            spec = requirement()
            envelope = charge_envelope().model_copy(update={"allowable_charge_time_s": limit})
            entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"rc-charge-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-time")).status
                == expected
            )

    asyncio.run(run())
