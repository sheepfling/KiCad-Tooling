"""Connector thermal ambient coverage agrees across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_contact_thermal import thermal_limit
from tests.test_connector_loaded_contacts import population

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_thermal_ambient_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for ambient, expected in ((50, "PASS"), (49, "FAIL")):
            item = contact().model_copy(
                update={
                    "loss_limit": _limit(),
                    "thermal_limit": thermal_limit().model_copy(
                        update={"maximum_ambient_c": ambient, "maximum_contact_temperature_c": 80}
                    ),
                }
            )
            spec = requirement(contacts=(item,))
            pop = population(((0, 50, 3),), count=1)
            pop = pop.model_copy(
                update={
                    "contact_ids": (item.id,),
                    "limits": (
                        pop.limits[0].model_copy(
                            update={
                                "minimum_loaded_contacts": 1,
                                "maximum_loaded_contacts": 1,
                            }
                        ),
                    ),
                }
            )
            entry = spec.requirements[0].model_copy(
                update={
                    "loaded_contact_populations": (pop,),
                }
            )
            parity.install_netlist_contract(
                netlist(),
                {"connector_contact_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"thermal-ambient-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(
                row for row in report.checks if row.id.endswith("/thermal-ambient-coverage")
            )
            assert check.status == expected

    asyncio.run(run())
