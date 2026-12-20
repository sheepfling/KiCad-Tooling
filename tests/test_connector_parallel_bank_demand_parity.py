"""Parallel bank demand checks agree across electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import netlist, requirement
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_parallel_bank_demand_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for allowance, expected in ((2, "PASS"), (1.5, "FAIL")):
            entry = _requirement(1.6)
            group = entry.current_groups[0].model_copy(
                update={"allowable_total_current_a": allowance}
            )
            entry = entry.model_copy(update={"current_groups": (group,)})
            spec = requirement().model_copy(update={"requirements": (entry,)})
            source = netlist()
            source = source.model_copy(
                update={
                    "nets": {"VBUS": ("J1.1", "J1.2")},
                    "pin_functions": {"J1.1": "VBUS", "J1.2": "VBUS"},
                }
            )
            parity.install_netlist_contract(source, {"connector_contact_ratings": spec})
            report, _, code = await parity.analyze_electrical(f"parallel-bank-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            check = next(c for c in report.checks if c.id.endswith("/parallel-bank-demand"))
            assert check.status == expected

    asyncio.run(run())


def test_parallel_derated_capacity_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    from tests.test_connector_current_derating import derating

    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for allowance, expected in ((2, "PASS"), (0.5, "FAIL")):
            entry = _requirement(1.6)
            curve = derating().model_copy(
                update={
                    "points": tuple(
                        point.model_copy(update={"allowable_current_a": allowance})
                        for point in derating().points
                    )
                }
            )
            entry = entry.model_copy(
                update={
                    "contacts": tuple(
                        contact.model_copy(update={"current_derating": curve})
                        for contact in entry.contacts
                    )
                }
            )
            spec = requirement().model_copy(update={"requirements": (entry,)})
            source = netlist()
            source = source.model_copy(
                update={
                    "nets": {"VBUS": ("J1.1", "J1.2")},
                    "pin_functions": {"J1.1": "VBUS", "J1.2": "VBUS"},
                }
            )
            parity.install_netlist_contract(source, {"connector_contact_ratings": spec})
            report, _, code = await parity.analyze_electrical(
                f"derated-capacity-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/parallel-demand")).status
                == expected
            )

    asyncio.run(run())
