"""Series capacitor tolerance bounds survive both electrical interfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_capacitor_series_nominal import _spec
from tests.test_capacitor_series_sharing import series_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def tolerance_spec():
    spec = _spec()
    group = spec.series_sharing[0]
    member = type(group.members[0]).model_validate(
        {
            **group.members[0].model_dump(),
            "minimum_capacitance_f": 1.2e-6,
            "maximum_capacitance_f": 1.8e-6,
            "capacitance_tolerance_fraction": 0.2,
            "capacitance_tolerance_basis": "Synthetic tolerance",
        }
    )
    lower = group.members[1].model_copy(
        update={"minimum_capacitance_f": 1.5e-6, "maximum_capacitance_f": 1.5e-6}
    )
    return spec.model_copy(
        update={
            "series_sharing": (
                group.model_copy(
                    update={"members": (member, lower), "maximum_stack_voltage_v": 19.2}
                ),
            )
        }
    )


def test_tolerance_parity(parity):
    async def run():
        parity.configured()
        observed = series_netlist()
        for value, expected in (("1.5uF", "PASS"), ("1uF", "FAIL")):
            source = observed.model_copy(
                update={
                    "components": {
                        **observed.components,
                        "C1": observed.components["C1"].model_copy(update={"value": value}),
                    }
                }
            )
            parity.install_netlist_contract(source, {"component_voltage_ratings": tolerance_spec()})
            report, _, code = await parity.analyze_electrical(f"series-tolerance-{value}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/nominal-capacitance")).status
                == expected
            )

    asyncio.run(run())
