"""Connector inventory evidence is checked on both electrical surfaces."""

import asyncio

import pytest

from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_rating_inventory_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for extra, expected in ((False, "PASS"), (True, "FAIL")):
            source = netlist()
            if extra:
                source = source.model_copy(update={"nets": {**source.nets, "EXTRA": ("J1.3",)}})
            parity.install_netlist_contract(source, {"connector_contact_ratings": requirement()})
            report, _, code = await parity.analyze_electrical(
                f"rating-inventory-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            identity = next(
                (
                    c
                    for c in report.checks
                    if c.id == "connector-contact-rating/host-connector/identity"
                ),
                None,
            )
            if identity is None:
                assert extra and any(
                    c.id == "connector-contact-ratings" and c.status == "FAIL"
                    for c in report.checks
                )
            else:
                assert identity.status == expected

    asyncio.run(run())
