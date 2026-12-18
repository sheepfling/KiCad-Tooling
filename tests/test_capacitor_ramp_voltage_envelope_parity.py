"""Ramp voltage span checks agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_ramp_voltage_envelope import ramp_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_ramp_voltage_span_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for change, expected in ((14, "PASS"), (14.01, "FAIL")):
            parity.install_netlist_contract(
                netlist(), {"component_voltage_ratings": ramp_spec(change)}
            )
            report, _, code = await parity.analyze_electrical(f"ramp-span-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(c for c in report.checks if c.id.endswith("/ramp-voltage-envelope"))
            assert check.status == expected

    asyncio.run(run())
