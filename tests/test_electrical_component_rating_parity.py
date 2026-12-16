"""CLI/MCP parity for authored component voltage and power limits."""

from __future__ import annotations

import asyncio

import pytest

from kicad_tooling.hwrepo.mosfet_stress_models import (
    MosfetOperatingState,
    MosfetVoltageInterval,
)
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
from tests.test_component_charging_envelope import charging
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_power_ratings import (
    netlist as component_power_netlist,
)
from tests.test_component_power_ratings import (
    requirement as component_power_requirement,
)
from tests.test_component_pulse_average import average_spec
from tests.test_component_pulse_budget import pulse_spec
from tests.test_component_resistive_stress import resistive_spec
from tests.test_component_reverse_voltage import reverse_voltage_spec
from tests.test_component_ripple_current import ripple_spec
from tests.test_component_ripple_loss import loss_spec
from tests.test_component_thermal_budget import thermal_spec
from tests.test_component_voltage_derating import derated_spec
from tests.test_component_voltage_ratings import (
    netlist as component_voltage_netlist,
)
from tests.test_component_voltage_ratings import (
    requirement as component_voltage_requirement,
)
from tests.test_component_voltage_transients import transient
from tests.test_mosfet_stress import multi_device_netlist, multi_device_requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run_component_voltage_rating_parity(parity) -> None:
    parity.configured()
    observed = component_voltage_netlist()
    parity.install_netlist_contract(
        observed,
        {"component_voltage_ratings": component_voltage_requirement()},
    )
    passed, _, pass_returncode = await parity.analyze_electrical("component-rating-pass")
    assert pass_returncode == 0
    pass_checks = {row.id: row for row in passed.checks}
    assert pass_checks["component-voltage-rating/input-capacitor/utilization"].status == "PASS"

    parity.install_netlist_contract(
        observed,
        {
            "component_voltage_ratings": component_voltage_requirement(
                maximum_expected_voltage_v=15.0
            )
        },
    )
    fault, _, fault_returncode = await parity.analyze_electrical("component-rating-fault")
    assert fault_returncode == 1
    fault_checks = {row.id: row for row in fault.checks}
    assert fault_checks["component-voltage-rating/input-capacitor/utilization"].status == "FAIL"

    for functions, expected in ((("+", "-"), "PASS"), (("-", "+"), "FAIL")):
        spec = component_voltage_requirement()
        entry = spec.requirements[0].model_copy(update={"expected_pin_functions": ("+", "-")})
        native = observed.model_copy(
            update={"pin_functions": dict(zip(("C1.1", "C1.2"), functions, strict=True))}
        )
        parity.install_netlist_contract(
            native,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"component-functions-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert checks["component-voltage-rating/input-capacitor/pin-1-function"].status == expected

    for voltage, expected in ((18.0, "PASS"), (18.01, "FAIL")):
        spec = component_voltage_requirement()
        entry = spec.requirements[0].model_copy(
            update={"voltage_transient": transient(maximum_voltage_v=voltage)}
        )
        parity.install_netlist_contract(
            observed,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"voltage-transient-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["component-voltage-rating/input-capacitor/transient-voltage"].status == expected
        )

    for allowance, expected in ((0.3, "PASS"), (0.299, "FAIL")):
        spec = component_voltage_requirement()
        entry = spec.requirements[0].model_copy(update={"charging_envelope": charging(allowance)})
        parity.install_netlist_contract(
            observed,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"charging-current-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["component-voltage-rating/input-capacitor/charging-current"].status == expected
        )

    for duration, expected in ((0.02, "PASS"), (0.0201, "FAIL")):
        spec = component_voltage_requirement()
        entry = spec.requirements[0].model_copy(update={"hold_up_envelope": hold_up(duration)})
        parity.install_netlist_contract(
            observed,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"hold-up-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["component-voltage-rating/input-capacitor/hold-up-duration"].status == expected
        )

    for resistance, expected in ((0, "PASS"), (1, "FAIL")):
        spec = component_voltage_requirement()
        envelope = hold_up(0.02).model_copy(
            update={
                "maximum_series_resistance_ohm": resistance,
                "series_resistance_basis": "Synthetic ESR",
            }
        )
        entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
        parity.install_netlist_contract(
            observed,
            {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"hold-up-esr-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        assert (
            next(c for c in report.checks if c.id.endswith("/hold-up-duration")).status == expected
        )


def test_constant_power_hold_up_matches_cli_and_mcp(parity) -> None:
    async def run():
        parity.configured()
        for duration, expected in ((0.0072, "PASS"), (0.00721, "FAIL")):
            spec = component_voltage_requirement()
            entry = spec.requirements[0].model_copy(
                update={"constant_power_hold_up": constant_power(duration)}
            )
            parity.install_netlist_contract(
                component_voltage_netlist(),
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"constant-power-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/constant-power-hold-up")).status
                == expected
            )

    asyncio.run(run())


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
        for rating, expected in ((21, "PASS"), (20, "FAIL")):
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
        for allowance, expected in ((4, "PASS"), (3.9, "FAIL")):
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


def test_component_voltage_rating_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_component_voltage_rating_parity(parity))


async def _run_reverse_voltage_parity(parity) -> None:
    parity.configured()
    for stress, expected, code in ((0.1, "PASS", 0), (0.2, "FAIL", 1)):
        parity.install_netlist_contract(
            component_voltage_netlist(),
            {"component_voltage_ratings": reverse_voltage_spec(stress, 0.1)},
        )
        report, _, returncode = await parity.analyze_electrical(f"reverse-voltage-{stress}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-voltage-rating/input-capacitor/reverse-voltage"].status == expected


def test_reverse_voltage_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_reverse_voltage_parity(parity))


async def _run_derated_voltage_parity(parity) -> None:
    parity.configured()
    for stress, expected, code in ((10, "PASS", 0), (10.01, "FAIL", 1)):
        parity.install_netlist_contract(
            component_voltage_netlist(), {"component_voltage_ratings": derated_spec(stress)}
        )
        report, _, returncode = await parity.analyze_electrical(f"derated-voltage-{stress}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert (
            checks["component-voltage-rating/input-capacitor/derated-utilization"].status
            == expected
        )


def test_derated_voltage_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_derated_voltage_parity(parity))


async def _run_ripple_current_parity(parity) -> None:
    parity.configured()
    for stress, expected, code in ((1, "PASS", 0), (1.01, "FAIL", 1)):
        parity.install_netlist_contract(
            component_voltage_netlist(), {"component_voltage_ratings": ripple_spec(stress)}
        )
        report, _, returncode = await parity.analyze_electrical(f"ripple-current-{stress}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-voltage-rating/input-capacitor/ripple-current"].status == expected


def test_ripple_current_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_ripple_current_parity(parity))


async def _run_ripple_loss_parity(parity) -> None:
    parity.configured()
    for allowance, expected, code in ((0.125, "PASS", 0), (0.12, "FAIL", 1)):
        parity.install_netlist_contract(
            component_voltage_netlist(), {"component_voltage_ratings": loss_spec(allowance)}
        )
        report, _, returncode = await parity.analyze_electrical(f"ripple-loss-{allowance}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-voltage-rating/input-capacitor/ripple-loss"].status == expected


def test_ripple_loss_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_ripple_loss_parity(parity))


async def _run_thermal_parity(parity) -> None:
    parity.configured()
    for limit, expected, code in ((60, "PASS", 0), (59.99, "FAIL", 1)):
        parity.install_netlist_contract(
            component_power_netlist(), {"component_power_ratings": thermal_spec(limit)}
        )
        report, _, returncode = await parity.analyze_electrical(f"thermal-budget-{limit}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-power-rating/sense-resistor/thermal-budget"].status == expected


def test_thermal_budget_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_thermal_parity(parity))


async def _run_resistive_stress_parity(parity) -> None:
    parity.configured()
    for power, expected, code in ((0.1, "PASS", 0), (0.099, "FAIL", 1)):
        parity.install_netlist_contract(
            component_power_netlist(), {"component_power_ratings": resistive_spec(power)}
        )
        report, _, returncode = await parity.analyze_electrical(f"resistive-stress-{power}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-power-rating/sense-resistor/resistive-stress"].status == expected


def test_resistive_stress_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_resistive_stress_parity(parity))


async def _run_pulse_parity(parity) -> None:
    parity.configured()
    for duration, expected, code in ((0.01, "PASS", 0), (0.011, "FAIL", 1)):
        parity.install_netlist_contract(
            component_power_netlist(), {"component_power_ratings": pulse_spec(duration=duration)}
        )
        report, _, returncode = await parity.analyze_electrical(f"pulse-duration-{duration}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-power-rating/sense-resistor/pulse-duration"].status == expected


def test_pulse_budget_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_pulse_parity(parity))


async def _run_pulse_average_parity(parity) -> None:
    parity.configured()
    for period, expected, code in ((0.8, "PASS", 0), (0.79, "FAIL", 1)):
        parity.install_netlist_contract(
            component_power_netlist(), {"component_power_ratings": average_spec(period)}
        )
        report, _, returncode = await parity.analyze_electrical(f"pulse-average-{period}")
        checks = {row.id: row for row in report.checks}
        assert returncode == code
        assert checks["component-power-rating/sense-resistor/pulse-average"].status == expected


def test_pulse_average_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_pulse_average_parity(parity))


async def _run_mosfet_stress_parity(parity) -> None:
    parity.configured()
    observed = multi_device_netlist()
    requirement = multi_device_requirement()
    parity.install_netlist_contract(observed, {"mosfet_stress": requirement})

    passed, _, pass_returncode = await parity.analyze_electrical("mosfet-stress-pass")
    assert pass_returncode == 0
    pass_checks = {row.id: row for row in passed.checks}
    for reference in ("q1", "q2"):
        assert pass_checks[f"mosfet-stress/switch-{reference}/state-on/vds"].status == "PASS"
        assert pass_checks[f"mosfet-stress/switch-{reference}/state-on/vgs"].status == "PASS"

    on_state = MosfetOperatingState(
        id="on",
        net_potentials={
            **requirement.states[1].net_potentials,
            "D_NET": MosfetVoltageInterval(minimum_v=80.0, maximum_v=80.0),
            "G_NET": MosfetVoltageInterval(minimum_v=25.0, maximum_v=25.0),
            "S_NET": MosfetVoltageInterval(minimum_v=0.0, maximum_v=0.0),
        },
    )
    stressed = requirement.model_copy(update={"states": (requirement.states[0], on_state)})
    parity.install_netlist_contract(observed, {"mosfet_stress": stressed})
    fault, _, fault_returncode = await parity.analyze_electrical("mosfet-stress-fault")
    assert fault_returncode == 1
    fault_checks = {row.id: row for row in fault.checks}
    assert fault_checks["mosfet-stress/switch-q1/state-on/vds"].status == "FAIL"
    assert fault_checks["mosfet-stress/switch-q1/state-on/vgs"].status == "FAIL"
    assert fault_checks["mosfet-stress/switch-q2/state-on/vds"].status == "PASS"
    assert fault_checks["mosfet-stress/switch-q2/state-on/vgs"].status == "PASS"


def test_mosfet_state_stress_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_mosfet_stress_parity(parity))


async def _run_component_power_rating_parity(parity) -> None:
    parity.configured()
    observed = component_power_netlist()
    parity.install_netlist_contract(
        observed,
        {"component_power_ratings": component_power_requirement()},
    )
    passed, _, pass_returncode = await parity.analyze_electrical("component-power-rating-pass")
    assert pass_returncode == 0
    pass_checks = {row.id: row for row in passed.checks}
    assert pass_checks["component-power-rating/sense-resistor/utilization"].status == "PASS"

    parity.install_netlist_contract(
        observed,
        {"component_power_ratings": component_power_requirement(maximum_expected_power_w=0.21)},
    )
    fault, _, fault_returncode = await parity.analyze_electrical("component-power-rating-fault")
    assert fault_returncode == 1
    fault_checks = {row.id: row for row in fault.checks}
    assert fault_checks["component-power-rating/sense-resistor/utilization"].status == "FAIL"


def test_component_power_rating_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_component_power_rating_parity(parity))
