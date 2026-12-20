"""Single-pulse thermal budgets agree across electrical interfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_pulse_thermal import thermal_budget

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_pulse_thermal_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for maximum, expected in ((56, "PASS"), (55, "FAIL")):
            budget = thermal_budget().model_copy(update={"maximum_contact_temperature_c": maximum})
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "pulse_limit": pulse_limit(),
                    "pulse_thermal_budget": budget,
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"pulse-thermal-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/pulse-thermal/temperature")
                ).status
                == expected
            )

    asyncio.run(run())


def test_periodic_thermal_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from tests.test_connector_periodic_thermal import (
        _contact,  # pyright: ignore[reportPrivateUsage]
    )

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for maximum, expected in ((72, "PASS"), (71, "FAIL")):
            item = _contact()
            assert item.pulse_thermal_budget is not None
            item = item.model_copy(
                update={
                    "pulse_thermal_budget": item.pulse_thermal_budget.model_copy(
                        update={"maximum_contact_temperature_c": maximum}
                    )
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(
                f"periodic-thermal-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/periodic-thermal/temperature")
                ).status
                == expected
            )

    asyncio.run(run())


def test_initial_temperature_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
    from kicad_tooling.hwrepo.connector_periodic_thermal import ConnectorPeriodicThermalBudget
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_contact_ratings import contact
    from tests.test_connector_contact_repetition import repetition_limit

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for initial, periodic, expected in (
            (51, False, "PASS"),
            (50.9, False, "FAIL"),
            (58, True, "PASS"),
            (51, True, "FAIL"),
        ):
            thermal = ConnectorContactThermalLimit(
                maximum_ambient_c=50,
                maximum_contact_temperature_c=100,
                thermal_resistance_c_per_w=10,
                basis="Synthetic steady state",
            )
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "pulse_limit": pulse_limit(),
                    "repetition_limit": repetition_limit().model_copy(
                        update={"minimum_period_s": 0.02, "allowable_rms_current_a": 4}
                    )
                    if periodic
                    else None,
                    "periodic_thermal_budget": ConnectorPeriodicThermalBudget(
                        minimum_valid_period_s=0.02,
                        maximum_valid_duration_s=0.01,
                        maximum_peak_impedance_c_per_w=1,
                        basis="Synthetic periodic impedance",
                    )
                    if periodic
                    else None,
                    "thermal_limit": thermal,
                    "pulse_thermal_budget": thermal_budget().model_copy(
                        update={
                            "initial_thermal_reference": "steady-state",
                            "maximum_initial_temperature_c": initial,
                            "maximum_contact_temperature_c": 100 if periodic else 67,
                        }
                    ),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(
                f"initial-temperature-{periodic}-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1), [
                (r.id, r.status, r.detail) for r in report.checks if r.status == "FAIL"
            ]
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/thermal/initial-temperature")
                ).status
                == expected
            )

    asyncio.run(run())


def test_transient_contact_ceiling_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for ceiling, expected in ((56, "PASS"), (55, "FAIL")):
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "pulse_limit": pulse_limit(),
                    "pulse_thermal_budget": thermal_budget().model_copy(
                        update={"maximum_contact_temperature_c": 100}
                    ),
                    "thermal_limit": ConnectorContactThermalLimit(
                        maximum_ambient_c=40,
                        maximum_contact_temperature_c=ceiling,
                        thermal_resistance_c_per_w=10,
                        basis="Synthetic installed contact ceiling",
                    ),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"contact-ceiling-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/pulse-thermal/temperature")
                ).status
                == expected
            )

    asyncio.run(run())


def test_pulse_resistance_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from tests.test_connector_pulse_loss import pulse_loss_limit

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for resistance, expected in ((0.1, "PASS"), (0.2, "FAIL")):
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "pulse_limit": pulse_limit(),
                    "pulse_loss_limit": pulse_loss_limit().model_copy(
                        update={"maximum_resistance_ohms": resistance}
                    ),
                    "pulse_thermal_budget": thermal_budget().model_copy(
                        update={"maximum_contact_temperature_c": 70}
                    ),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(
                f"pulse-resistance-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/pulse-thermal/temperature")
                ).status
                == expected
            )

    asyncio.run(run())
