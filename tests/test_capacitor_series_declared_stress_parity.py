"""Series stress envelope checks agree across CLI and MCP."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_declared_series_stress_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run():
        parity.configured()
        for declared, expected in ((16, "PASS"), (15.99, "FAIL")):
            spec = series_spec(24)
            upper, lower = spec.requirements
            upper = upper.model_copy(
                update={"maximum_expected_voltage_v": declared, "rated_working_voltage_v": 40}
            )
            lower = lower.model_copy(
                update={"maximum_expected_voltage_v": 16, "rated_working_voltage_v": 40}
            )
            spec = spec.model_copy(update={"requirements": (upper, lower)})
            parity.install_netlist_contract(series_netlist(), {"component_voltage_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"declared-series-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(
                c for c in report.checks if c.id == "capacitor-series/stack/upper/declared-stress"
            )
            assert check.status == expected

    asyncio.run(run())
