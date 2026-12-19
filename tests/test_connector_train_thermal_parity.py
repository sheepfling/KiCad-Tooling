"""Pulse-train heating affects the same contact temperature on both surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_contact_repetition import repetition_limit
from tests.test_connector_contact_thermal import thermal_limit

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_train_thermal_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for ceiling, expected in ((60, "PASS"), (55, "FAIL")):
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "thermal_limit": thermal_limit().model_copy(
                        update={"maximum_contact_temperature_c": ceiling}
                    ),
                    "pulse_limit": pulse_limit(),
                    "repetition_limit": repetition_limit(),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"train-thermal-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(row for row in report.checks if row.id.endswith("/temperature"))
            assert check.status == expected

    asyncio.run(run())
