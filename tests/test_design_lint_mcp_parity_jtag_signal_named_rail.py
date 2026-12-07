"""CLI and MCP parity for JTAG pins assigned to named rails."""

from __future__ import annotations

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.contextual_com_parity_support import source_bound_com_named_rail_cli_mcp_parity
from tests.design_lint_fixtures.jtag_signal_named_rail import jtag_signal_named_rail_netlist
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt

RULE_ID = "bus.jtag_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


class _JtagSignalNamedRailParity(McpParityHarness):
    async def _case_jtag_signal_named_rail_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        source = jtag_signal_named_rail_netlist(rail_pins={"1": "GND", "3": "+3V3"})
        netlist.write_text(peer_pin_netlist_xml(source), encoding="utf-8")
        self.rehash_native_netlist(native)
        native_summary = read_model(native, ValidationSummary)
        install_source_bound_drc_receipt(
            self.root,
            native,
            board_path=self.island / "kicad/controller.kicad_pcb",
            kicad_version=native_summary.checks["toolchain"].observed_version,
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = contract.design_lint or DesignLintPolicy()
        overrides = {item.rule_id: item for item in policy.rules}
        overrides[RULE_ID] = DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="review",
            reason="Exercise the synthetic JTAG signal named-rail heuristic.",
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": policy.model_copy(
                        update={"rules": tuple(overrides[key] for key in sorted(overrides))}
                    )
                }
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:
            cli = await self.cli(
                "kicad_tooling.design_lint",
                DesignLintReport,
                "--project",
                "controller",
                "--native-summary",
                str(native),
                expected_exit=1,
            )
            mcp = await self.call(
                client,
                "inspect_design_lint",
                DesignLintReport,
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(self.root).as_posix(),
                },
            )

        self.assertEqual(cli, mcp)
        findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        assert tuple(item.subject for item in findings) == (
            "U1.1: JTAG_TCK on return-like net GND",
            "U1.3: JTAG_TDI on supply-like net +3V3",
        )

    async def _case_jtag_com_power_symbol_cli_mcp_parity(self) -> None:
        report = await source_bound_com_named_rail_cli_mcp_parity(
            self,
            rule_id=RULE_ID,
            observed=jtag_signal_named_rail_netlist(rail_pins={"1": "COM"}),
            fixture_directory="jtag-com-global-power-symbol",
            reason="Exercise source-bound global COM context for JTAG review.",
        )
        findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

        assert tuple(item.subject for item in findings) == (
            "U1.1: JTAG_TCK on return-like net COM",
        )


def test_jtag_signal_named_rail_cli_mcp_parity() -> None:
    run_mcp_parity(_JtagSignalNamedRailParity, "_case_jtag_signal_named_rail_cli_mcp_parity")


def test_jtag_com_power_symbol_cli_mcp_parity() -> None:
    run_mcp_parity(_JtagSignalNamedRailParity, "_case_jtag_com_power_symbol_cli_mcp_parity")
