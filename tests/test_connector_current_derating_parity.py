"""Contact derating uses the same reviewed curve on both interfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_current_derating import derating

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_current_derating_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for current, expected in ((1.2, "PASS"), (1.21, "FAIL")):
            item = contact(maximum_expected_current_a=current).model_copy(
                update={"current_derating": derating()}
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(
                f"current-derating-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row for row in report.checks if row.id.endswith("/current-derating/current")
                ).status
                == expected
            )

    asyncio.run(run())


def test_peak_derating_reference_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_pulse_thermal import thermal_budget

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for temperature, expected in ((56, "PASS"), (55, "FAIL")):
            curve = derating().model_copy(
                update={
                    "thermal_reference": "contact-peak",
                    "maximum_operating_temperature_c": temperature,
                }
            )
            item = contact().model_copy(
                update={
                    "current_derating": curve,
                    "loss_limit": _limit(),
                    "pulse_limit": pulse_limit(),
                    "pulse_thermal_budget": thermal_budget(),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"peak-derating-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    row
                    for row in report.checks
                    if row.id.endswith("/current-derating/thermal-reference")
                ).status
                == expected
            )

    asyncio.run(run())
