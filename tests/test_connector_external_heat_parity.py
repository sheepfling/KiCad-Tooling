"""External contact heat bounds agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_contact_thermal import thermal_limit

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_external_heat_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for heat, expected in ((0, "PASS"), (0.01, "FAIL")):
            item = contact(maximum_expected_current_a=1).model_copy(
                update={
                    "loss_limit": _limit(),
                    "thermal_limit": thermal_limit().model_copy(
                        update={
                            "maximum_contact_temperature_c": 45,
                            "maximum_external_heat_w": heat,
                            "external_heat_basis": "Synthetic neighbor heat",
                        }
                    ),
                }
            )
            parity.install_netlist_contract(
                netlist(), {"connector_contact_ratings": requirement(contacts=(item,))}
            )
            report, _, code = await parity.analyze_electrical(f"external-heat-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(row for row in report.checks if row.id.endswith("/temperature"))
            assert check.status == expected

    asyncio.run(run())
