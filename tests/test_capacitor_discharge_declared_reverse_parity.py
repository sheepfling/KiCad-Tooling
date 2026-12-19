"""Discharge reverse envelope checks agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_series_sharing import discharge_stack

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_discharge_reverse_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for declared, expected in ((2.67, "PASS"), (2.66, "FAIL")):
            spec, observed = discharge_stack(4)
            upper, lower = spec.requirements
            upper = upper.model_copy(update={"maximum_expected_reverse_voltage_v": declared})
            spec = spec.model_copy(update={"requirements": (upper, lower)})
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, code = await parity.analyze_electrical(
                f"discharge-reverse-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            check = next(
                c for c in report.checks if c.id.endswith("/upper/discharge-declared-reverse")
            )
            assert check.status == expected

    asyncio.run(run())
