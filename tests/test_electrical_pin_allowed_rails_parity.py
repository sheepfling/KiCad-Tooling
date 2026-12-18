"""CLI and MCP agree on authored allowed and forbidden pin rails."""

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
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run_allowed_pin_rails_match_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    parity.configured()
    requirement = PinConnectivityAnalysis(
        basis="Synthetic rail allocation",
        rules=(
            PinRelationshipRule(
                id="reviewed-rails",
                basis="Synthetic permitted supply rails",
                topology="assigned",
                pins=("J1.1", "J2.1"),
                allowed_nets=("RAIL_A", "RAIL_B"),
                forbidden_nets=("RETURN",),
            ),
        ),
    )
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic power port", footprint="")
            for reference in ("J1", "J2")
        },
        nets={"RAIL_A": ("J1.1",), "RETURN": ("J2.1",)},
        component_symbols={"J1": "Synthetic:Port", "J2": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1",), "J2": ("1",)},
    )
    parity.install_netlist_contract(observed, {"pin_connectivity": requirement})
    cli_report, mcp_report, returncode = await parity.analyze_electrical("reviewed-rails")
    assert returncode == 1 and cli_report.checks == mcp_report.checks
    for report in (cli_report, mcp_report):
        check = next(item for item in report.checks if item.id == "pin-connectivity/reviewed-rails")
        assert check.status == "FAIL"
        assert "J2.1" in check.detail and "outside allowed nets" in check.detail


def test_allowed_pin_rails_match_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    asyncio.run(_run_allowed_pin_rails_match_cli_and_mcp(parity))
