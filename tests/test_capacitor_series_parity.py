"""Series capacitor parity regressions."""

from __future__ import annotations

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_capacitor_dc_balancing import (
    balanced_power_stack,
    balanced_stack,
    balanced_voltage_stack,
    leakage_power_stack,
    leakage_screen_stack,
    leakage_voltage_stack,
    short_resistor_stack,
)
from tests.test_capacitor_series_sharing import (
    discharge_stack,
    initial_voltage_stack,
    series_netlist,
    series_spec,
    single_short_stack,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_series_capacitor_sharing_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for voltage, expected in ((19.2, "PASS"), (24, "FAIL")):
            parity.install_netlist_contract(
                series_netlist(), {"component_voltage_ratings": series_spec(voltage)}
            )
            report, _, code = await parity.analyze_electrical(
                f"series-capacitor-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id == "capacitor-series/stack/upper/voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_dc_balancing_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for voltage, expected in ((19.2, "PASS"), (24, "FAIL")):
            spec, observed = balanced_stack(voltage)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"dc-balancing-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id == "capacitor-series/stack/upper/dc-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_balance_power_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((1.44, "PASS"), (1.43, "FAIL")):
            spec, observed = balanced_power_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"balance-power-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id == "capacitor-series/stack/upper/balance-power"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_balance_voltage_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((20, "PASS"), (19, "FAIL")):
            spec, observed = balanced_voltage_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"balance-voltage-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/balance-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_leakage_screen_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for leakage, expected in ((0.0004, "PASS"), (0.0005, "FAIL")):
            spec, observed = leakage_screen_stack(leakage)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"leakage-screen-{expected.lower()}")
            assert (
                next(
                    c for c in report.checks if c.id == "capacitor-series/stack/leakage-screen"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_leakage_power_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((2.586, "PASS"), (2.58, "FAIL")):
            spec, observed = leakage_power_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"leakage-power-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/leakage-adjusted-power"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_leakage_resistor_voltage_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((16.08, "PASS"), (16.07, "FAIL")):
            spec, observed = leakage_voltage_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(
                f"leakage-resistor-voltage-{expected.lower()}"
            )
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/leakage-adjusted-resistor-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_single_short_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for rating, expected in ((24, "PASS"), (23, "FAIL")):
            spec, observed = single_short_stack(rating)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"single-short-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/single-short-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_single_short_resistor_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((24, "PASS"), (23, "FAIL")):
            spec, observed = short_resistor_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"short-resistor-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/single-short-resistor-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_initial_voltage_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for rating, expected in ((20, "PASS"), (19, "FAIL")):
            spec, observed = initial_voltage_stack(rating)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"initial-voltage-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/initial-voltage-bound"
                ).status
                == expected
            )

    asyncio.run(run())


def test_capacitor_discharge_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for allowance, expected in ((3, "PASS"), (2.6, "FAIL")):
            spec, observed = discharge_stack(allowance)
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, _ = await parity.analyze_electrical(f"discharge-{expected.lower()}")
            assert (
                next(
                    c
                    for c in report.checks
                    if c.id == "capacitor-series/stack/upper/discharge-reverse-voltage"
                ).status
                == expected
            )

    asyncio.run(run())


def test_series_balance_terminal_identity_matches_cli_and_mcp(parity) -> None:
    async def run() -> None:
        parity.configured()
        for wrong, expected in ((False, "PASS"), (True, "FAIL")):
            spec, observed = balanced_stack(19.2)
            if wrong:
                group = spec.series_sharing[0]
                resistor = group.dc_balancing[0]
                changed = resistor.model_copy(update={"pins": ("R1.1a", "R1.2")})
                group = group.model_copy(
                    update={"dc_balancing": (changed, *group.dc_balancing[1:])}
                )
                spec = spec.model_copy(update={"series_sharing": (group,)})
                observed = observed.model_copy(
                    update={
                        "component_pin_numbers": {
                            **observed.component_pin_numbers,
                            "R1": ("1A", "2"),
                        },
                        "nets": {
                            net: tuple("R1.1A" if pin == "R1.1" else pin for pin in pins)
                            for net, pins in observed.nets.items()
                        },
                    }
                )
            parity.install_netlist_contract(observed, {"component_voltage_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"balance-pin-identity-{wrong}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id == "capacitor-series/stack/topology"
                ).status
                == expected
            )

    asyncio.run(run())
