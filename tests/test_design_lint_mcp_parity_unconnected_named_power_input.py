"""CLI and MCP parity for custom-function connector power-input review."""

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
)
from tests.mcp_parity_support import (
    McpParityHarness,
    run_mcp_parity,
    semantic_design_lint_report,
)

RULE_ID = "connector.unconnected_named_power_input"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


class _NamedPowerInputParityCases(McpParityHarness):
    async def _case_named_power_input_open_matches_between_cli_and_mcp(self) -> None:
        native = self.native_evidence()
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = contract.design_lint or DesignLintPolicy()
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": policy.model_copy(
                        update={
                            "rules": (
                                *policy.rules,
                                DesignLintRuleOverride(
                                    rule_id=RULE_ID,
                                    mode="review",
                                    reason="Synthetic parity case reviews an open custom power input.",
                                ),
                            )
                        }
                    )
                }
            ),
        )

        def write_netlist(*, connected: bool) -> None:
            components = (
                '<comp ref="J1"><value>Synthetic named power input</value>'
                "<footprint>Synthetic:SingleContact</footprint>"
                '<libsource lib="Synthetic" part="NamedPowerInputPort"/></comp>'
            )
            libparts = (
                '<libpart lib="Synthetic" part="NamedPowerInputPort"><pins>'
                '<pin num="1" name="USB_VBUS" type="power_in"/>'
                '<pin num="2" name="GND" type="passive"/>'
                "</pins></libpart>"
            )
            input_net = '<net name="USB_VBUS"><node ref="J1" pin="1"/></net>' if connected else ""
            netlist = (
                f"<export><components>{components}</components><libparts>{libparts}</libparts>"
                '<nets><net name="GND"><node ref="J1" pin="2"/></net>'
                f"{input_net}</nets></export>"
            )
            (native.parent / "netlist.xml").write_text(netlist, encoding="utf-8")
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:
            for connected in (False, True):
                write_netlist(connected=connected)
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
                self.assertEqual(semantic_design_lint_report(cli), semantic_design_lint_report(mcp))
                findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
                self.assertEqual(len(findings), int(not connected))
                if not connected:
                    self.assertEqual(findings[0].evidence["native_pin_function"], ("USB_VBUS",))
                    self.assertEqual(findings[0].evidence["pin_electrical_type"], ("power_in",))


def test_named_power_input_open_matches_between_cli_and_mcp() -> None:
    run_mcp_parity(
        _NamedPowerInputParityCases,
        "_case_named_power_input_open_matches_between_cli_and_mcp",
    )
