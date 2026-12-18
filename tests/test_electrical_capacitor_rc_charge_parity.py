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


def test_reverse_charge_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_reverse import reverse_envelope

    async def run():
        parity.configured()
        for initial, expected in ((15, "PASS"), (16, "FAIL")):
            spec = requirement(rated_voltage_v=24, maximum_expected_voltage_v=16)
            entry = spec.requirements[0].model_copy(
                update={"rc_charge": reverse_envelope(maximum_initial_voltage_v=initial)}
            )
            parity.install_netlist_contract(
                netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"reverse-charge-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1), [
                c for c in report.checks if c.status == "FAIL"
            ]
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-reverse-current")).status
                == expected
            )

    asyncio.run(run())


def test_charge_path_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor

    async def run():
        parity.configured()
        for fitted, expected in ((True, "PASS"), (False, "FAIL")):
            observed = charge_path_netlist()
            if not fitted:
                observed = observed.model_copy(update={"dnp_components": ("R1",)})
            spec = requirement()
            envelope = charge_envelope().model_copy(update={"resistor": charge_resistor()})
            entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"charge-path-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-path")).status
                == expected
            )

    asyncio.run(run())


def test_charge_tolerance_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_path import charge_path_netlist
    from tests.test_capacitor_rc_charge_tolerance import charge_resistor, tolerant_charge_netlist

    async def run():
        parity.configured()
        for value, expected in (("150", "PASS"), ("200", "FAIL")):
            spec = requirement()
            resistor = charge_resistor().model_copy(
                update={
                    "minimum_nominal_ohm": 120,
                    "maximum_nominal_ohm": 180,
                    "value_basis": "Synthetic nominal range",
                    "tolerance_fraction": 0.1,
                    "tolerance_basis": "Synthetic tolerance",
                }
            )
            envelope = charge_envelope().model_copy(update={"resistor": resistor})
            entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
            observed = tolerant_charge_netlist(value) if value != "150" else charge_path_netlist()
            if value == "150":
                part = observed.components["R1"].model_copy(update={"value": value})
                observed = observed.model_copy(
                    update={"components": {**observed.components, "R1": part}}
                )
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(
                f"charge-tolerance-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1), [
                c for c in report.checks if c.status == "FAIL"
            ]
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-path")).status
                == expected
            )

    asyncio.run(run())


def test_charge_stress_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    async def run():
        parity.configured()
        for power, expected in ((1.44, "PASS"), (1.439, "FAIL")):
            spec = requirement()
            charge = charge_envelope().model_copy(
                update={"resistor": charge_resistor(), "stress": charge_stress(power=power)}
            )
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                charge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"charge-stress-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-peak-power")).status
                == expected
            )

    asyncio.run(run())


def test_charge_source_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_path import charge_resistor
    from tests.test_capacitor_rc_charge_source import source_endpoint, source_netlist

    async def run():
        parity.configured()
        for dnp, expected in ((False, "PASS"), (True, "FAIL")):
            observed = source_netlist()
            if dnp:
                observed = observed.model_copy(update={"dnp_components": ("J1",)})
            spec = requirement()
            charge = charge_envelope().model_copy(
                update={"resistor": charge_resistor(), "source_endpoint": source_endpoint()}
            )
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"charge-source-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-path")).status
                == expected
            )

    asyncio.run(run())


def test_repeated_charge_power_matches_cli_and_mcp(parity):
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    async def run():
        parity.configured()
        for allowance, expected in ((0.036, "PASS"), (0.0359, "FAIL")):
            spec = requirement()
            stress = charge_stress().model_copy(
                update={
                    "minimum_repetition_period_s": 2,
                    "allowable_average_power_w": allowance,
                    "repetition_basis": "Synthetic period",
                    "average_power_basis": "Synthetic allowance",
                }
            )
            charge = charge_envelope().model_copy(
                update={"resistor": charge_resistor(), "stress": stress}
            )
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                charge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"charge-average-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/rc-charge-average-power")).status
                == expected
            )

    asyncio.run(run())


def test_charge_peak_limits_match_cli_and_mcp(parity) -> None:
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    async def run() -> None:
        parity.configured()
        for current, voltage, expected in ((0.12, 12, "PASS"), (0.119, 11.9, "FAIL")):
            spec = requirement()
            stress = charge_stress().model_copy(
                update={
                    "allowable_peak_current_a": current,
                    "current_basis": "Synthetic current",
                    "allowable_peak_voltage_v": voltage,
                    "voltage_basis": "Synthetic voltage",
                }
            )
            charge = charge_envelope().model_copy(
                update={"resistor": charge_resistor(), "stress": stress}
            )
            entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
            parity.install_netlist_contract(
                charge_path_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"charge-peaks-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            for suffix in ("rc-charge-peak-current", "rc-charge-peak-voltage"):
                assert (
                    next(item for item in report.checks if item.id.endswith("/" + suffix)).status
                    == expected
                )

    asyncio.run(run())
