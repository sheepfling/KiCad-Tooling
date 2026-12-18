"""CLI and MCP agree on periodic thermal scope and temperature."""

import asyncio

import pytest

from kicad_tooling.hwrepo.component_transient_thermal_models import ComponentPeriodicThermal
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_repetition import repetition_spec
from tests.test_component_transient_thermal import thermal

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_periodic_thermal_parity(parity):
    async def run():
        parity.configured()
        for minimum, expected in ((0.02, "PASS"), (0.021, "FAIL")):
            spec = repetition_spec(0.02)
            periodic = ComponentPeriodicThermal(
                minimum_valid_period_s=minimum,
                maximum_valid_duration_s=0.01,
                maximum_peak_impedance_c_per_w=10,
                basis="Synthetic periodic impedance",
            )
            entry = spec.requirements[0].model_copy(
                update={"transient_thermal": thermal().model_copy(update={"periodic": periodic})}
            )
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"periodic-{minimum}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/transient-thermal-scope")).status
                == expected
            )
        spec = repetition_spec(0.02)
        for off_time, expected in ((0.01, "PASS"), (0.0101, "FAIL")):
            periodic = ComponentPeriodicThermal(
                minimum_valid_period_s=0.02,
                maximum_valid_duration_s=0.01,
                maximum_peak_impedance_c_per_w=10,
                basis="Synthetic periodic impedance",
                minimum_valid_off_time_s=off_time,
                off_time_basis="Synthetic recovery interval",
            )
            entry = spec.requirements[0].model_copy(
                update={"transient_thermal": thermal().model_copy(update={"periodic": periodic})}
            )
            parity.install_netlist_contract(
                netlist(),
                {"component_power_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"periodic-off-time-{off_time}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/transient-thermal-scope")).status
                == expected
            )

    asyncio.run(run())
