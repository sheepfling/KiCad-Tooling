"""Precharge stress consistency agrees across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_series_sharing import initial_voltage_stack

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_initial_declared_stress_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for declared, expected in ((15.34, "PASS"), (15.33, "FAIL")):
            spec, observed = initial_voltage_stack(40)
            upper, lower = spec.requirements
            upper = upper.model_copy(update={"maximum_expected_voltage_v": declared})
            spec = spec.model_copy(update={"requirements": (upper, lower)})
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, code = await parity.analyze_electrical(
                f"initial-declared-{expected.lower()}"
            )
            assert code == 1  # The separate ideal-series declared bound is 16 V.
            check = next(
                c for c in report.checks if c.id.endswith("/upper/initial-declared-stress")
            )
            assert check.status == expected

    asyncio.run(run())
