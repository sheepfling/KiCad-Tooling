"""Preserve explicit native open-pin conflicts across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_discharge_open_pin_matches_cli_and_mcp(parity):
    async def run():
        parity.configured()
        spec = requirement()
        envelope = discharge_envelope().model_copy(update={"resistor": discharge_resistor()})
        entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
        observed = discharge_path_netlist().model_copy(
            update={"unconnected_nets": {"unconnected-(R1-Pad2)": ("R1.2",)}}
        )
        parity.install_netlist_contract(
            observed,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical("discharge-open-pin")
        assert code == 1
        assert next(c for c in report.checks if c.id.endswith("/discharge-path")).status == "FAIL"
        assert (
            next(c for c in report.checks if c.id.endswith("/discharge-time")).status
            == "NOT_APPLICABLE"
        )

    asyncio.run(run())
