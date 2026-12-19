"""Periodic connector heating agrees across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_contact_repetition import repetition_limit

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_contact_repetition_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for allowance, expected in ((2, "PASS"), (1.99, "FAIL")):
            limit = repetition_limit().model_copy(update={"allowable_rms_current_a": allowance})
            item = contact().model_copy(
                update={"pulse_limit": pulse_limit(), "repetition_limit": limit}
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(
                f"contact-repetition-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            check = next(row for row in report.checks if row.id.endswith("/repetition/rms"))
            assert check.status == expected

    asyncio.run(run())
