"""CLI/MCP parity for capacitor discharge requirements."""

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_component_voltage_ratings import netlist as component_voltage_netlist
from tests.test_component_voltage_ratings import requirement as component_voltage_requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_discharge_time_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_time import discharge_envelope

    async def run():
        parity.configured()
        for duration, expected in ((3, "PASS"), (2, "FAIL")):
            spec = component_voltage_requirement()
            entry = spec.requirements[0].model_copy(
                update={"discharge_time": discharge_envelope(duration)}
            )
            parity.install_netlist_contract(
                component_voltage_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"discharge-time-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-time")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_path_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    async def run():
        parity.configured()
        for fitted, expected in ((True, "PASS"), (False, "FAIL")):
            observed = discharge_path_netlist()
            if not fitted:
                observed = observed.model_copy(update={"dnp_components": ("R1",)})
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(update={"resistor": discharge_resistor()})
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"discharge-path-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-path")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_stress_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_stress import discharge_stress
    from tests.test_capacitor_discharge_time import discharge_envelope

    async def run():
        parity.configured()
        for power, energy, expected in ((0.2, 0.05, "PASS"), (0.199, 0.049, "FAIL")):
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={
                    "resistor": discharge_resistor(),
                    "stress": discharge_stress(power=power, energy=energy),
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                discharge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-stress-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert all(
                next(c for c in report.checks if c.id.endswith("/" + suffix)).status == expected
                for suffix in ("discharge-peak-power", "discharge-energy")
            )

    asyncio.run(run())


def test_discharge_current_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_current import current_stress
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    async def run():
        parity.configured()
        for limit, expected in ((0.02, "PASS"), (0.0199, "FAIL")):
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={
                    "resistor": discharge_resistor(),
                    "stress": current_stress(limit),
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                discharge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-current-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-peak-current")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_voltage_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_voltage import voltage_stress

    async def run():
        parity.configured()
        for limit, expected in ((10, "PASS"), (9.9, "FAIL")):
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={
                    "resistor": discharge_resistor(),
                    "stress": voltage_stress(limit),
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                discharge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-voltage-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-peak-voltage")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_average_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_average import average_stress
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    async def run():
        parity.configured()
        for limit, expected in ((0.025, "PASS"), (0.0249, "FAIL")):
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={
                    "resistor": discharge_resistor(),
                    "stress": average_stress(limit),
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                discharge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-average-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-average-power")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_value_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_value import bounded_resistor

    async def run():
        parity.configured()
        for value, expected in (("1k", "PASS"), ("2k", "FAIL")):
            observed = discharge_path_netlist()
            part = observed.components["R1"].model_copy(update={"value": value})
            observed = observed.model_copy(
                update={"components": {**observed.components, "R1": part}}
            )
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={"resistor": bounded_resistor(), "maximum_discharge_resistance_ohm": 1100}
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"discharge-value-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1), [
                c for c in report.checks if c.status == "FAIL"
            ]
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-path")).status
                == expected
            )

    asyncio.run(run())


def test_discharge_tolerance_matches_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist
    from tests.test_capacitor_discharge_stress import discharge_stress
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_tolerance import tolerance_resistor

    async def run():
        parity.configured()
        for fraction, expected in ((0, "PASS"), (0.1, "FAIL")):
            spec = component_voltage_requirement()
            envelope = discharge_envelope().model_copy(
                update={
                    "resistor": tolerance_resistor(fraction),
                    "stress": discharge_stress(),
                    "maximum_discharge_resistance_ohm": 1100,
                }
            )
            entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
            observed = discharge_path_netlist()
            if fraction:
                part = observed.components["R1"].model_copy(update={"value": "1.1k"})
                observed = observed.model_copy(
                    update={"components": {**observed.components, "R1": part}}
                )
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"discharge-tolerance-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1), "\n".join(
                c.detail for c in report.checks if c.status == "FAIL"
            )
            assert (
                next(c for c in report.checks if c.id.endswith("/discharge-path")).status
                == expected
            )

    asyncio.run(run())
