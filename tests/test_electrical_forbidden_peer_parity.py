"""CLI and MCP agree on exact forbidden peer isolation."""

import asyncio

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def run_forbidden_peer_parity(parity: ElectricalParityHarness) -> None:
    parity.configured()
    requirement = PinConnectivityAnalysis(
        basis="Synthetic isolation",
        reviewed_pin_inventories={"J1": ("1",)},
        rules=(
            PinRelationshipRule(
                id="isolated",
                basis="Reviewed isolation",
                topology="assigned",
                pins=("J1.1",),
                forbidden_peer_pins=("U1.2",),
            ),
            PinRelationshipRule(
                id="fanout",
                basis="Reviewed point-to-point connection",
                topology="assigned",
                pins=("J1.1",),
                maximum_external_references=0,
                expected_pin_functions={"J1.1": "GND"},
            ),
        ),
    )
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Port", "U1": "Synthetic:Device"},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2")},
        complete_symbol_inventories=("J1", "U1"),
        nets={"RAIL": ("J1.1", "U1.2"), "OTHER": ("U1.1",)},
    )
    parity.install_netlist_contract(observed, {"pin_connectivity": requirement})
    cli, mcp, returncode = await parity.analyze_electrical("forbidden-peer")
    assert returncode == 1 and cli.checks == mcp.checks
    for report in (cli, mcp):
        check = next(item for item in report.checks if item.id == "pin-connectivity/isolated")
        assert check.status == "FAIL" and "U1.2 shares forbidden net" in check.detail
        fanout = next(item for item in report.checks if item.id == "pin-connectivity/fanout")
        assert fanout.status == "FAIL" and "excessive external fanout" in fanout.detail
        assert "pin function mismatches" in fanout.detail
        inventory = next(
            item for item in report.checks if item.id == "pin-connectivity/inventory/J1"
        )
        assert inventory.status == "PASS"


def test_forbidden_peer_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    asyncio.run(run_forbidden_peer_parity(parity))
