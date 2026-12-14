"""CLI and MCP parity for generic connector power-input open-outlier review."""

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

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "connector.generic_peer_power_input_open_outlier"
UNANCHORED_RULE_ID = "connector.generic_peer_power_input_open_outlier_unanchored"


class _GenericPowerInputOpenOutlierParityCases(McpParityHarness):
    async def _case_generic_power_input_open_outlier_matches_between_cli_and_mcp(self) -> None:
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
                                    reason="Synthetic parity fixture reviews generic peer opens",
                                ),
                                DesignLintRuleOverride(
                                    rule_id="connector.unconnected_power_input",
                                    mode="off",
                                    reason="Synthetic parity fixture isolates the peer rule",
                                ),
                            )
                        }
                    )
                }
            ),
        )

        def write_netlist(*, fault: bool) -> None:
            components = "".join(
                f'<comp ref="{reference}"><value>Synthetic generic power peer</value>'
                "<footprint>Synthetic:2Pin</footprint>"
                '<fields><field name="PART_ID">SYNTHETIC-GENERIC-POWER-001</field></fields>'
                f'<libsource lib="Synthetic" part="Port{alias}"/></comp>'
                for reference, alias in (("J1", "A"), ("J2", "B"))
            )
            libparts = "".join(
                f'<libpart lib="Synthetic" part="Port{alias}"><pins>'
                '<pin num="1" name="Pin_1" type="power_in"/>'
                '<pin num="2" name="Pin_2" type="passive"/>'
                "</pins></libpart>"
                for alias in ("A", "B")
            )
            target_net = (
                '<net name="VBUS"><node ref="J1" pin="1"/></net>'
                if fault
                else '<net name="VBUS"><node ref="J1" pin="1"/><node ref="J2" pin="1"/></net>'
            )
            netlist = (
                f"<export><components>{components}</components><libparts>{libparts}</libparts>"
                '<nets><net name="SIGNAL"><node ref="J1" pin="2"/>'
                f'<node ref="J2" pin="2"/></net>{target_net}</nets></export>'
            )
            path = native.parent / "netlist.xml"
            path.write_text(netlist, encoding="utf-8")
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:
            for fault in (True, False):
                write_netlist(fault=fault)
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
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertEqual(findings[0].evidence["assigned_net"], ("VBUS",))
                    self.assertEqual(findings[0].evidence["open_peer_pins"], ("J2.1",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_generic_power_input_open_outlier_matches_between_cli_and_mcp() -> None:
    run_mcp_parity(
        _GenericPowerInputOpenOutlierParityCases,
        "_case_generic_power_input_open_outlier_matches_between_cli_and_mcp",
    )


class _UnanchoredPowerInputOpenOutlierParityCases(McpParityHarness):
    async def _case_unanchored_generic_power_input_open_outlier_matches_between_cli_and_mcp(
        self,
    ) -> None:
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
                                    rule_id=UNANCHORED_RULE_ID,
                                    mode="review",
                                    reason="Synthetic parity fixture reviews unanchored peer opens",
                                ),
                                DesignLintRuleOverride(
                                    rule_id="connector.unconnected_power_input",
                                    mode="off",
                                    reason="Synthetic parity fixture isolates grouped context",
                                ),
                            )
                        }
                    )
                }
            ),
        )

        def write_netlist(*, fault: bool) -> None:
            components = "".join(
                f'<comp ref="{reference}"><value>Synthetic generic power peer</value>'
                "<footprint>Synthetic:2Pin</footprint>"
                '<fields><field name="PART_ID">SYNTHETIC-GENERIC-POWER-001</field></fields>'
                f'<libsource lib="Synthetic" part="Port{alias}"/></comp>'
                for reference, alias in (("J1", "A"), ("J2", "B"))
            )
            libparts = "".join(
                f'<libpart lib="Synthetic" part="Port{alias}"><pins>'
                '<pin num="1" name="Pin_1" type="power_in"/>'
                '<pin num="2" name="Pin_2" type="passive"/>'
                "</pins></libpart>"
                for alias in ("A", "B")
            )
            target_net = (
                '<net name="VBUS"><node ref="J1" pin="1"/></net>'
                if fault
                else '<net name="VBUS"><node ref="J1" pin="1"/><node ref="J2" pin="1"/></net>'
            )
            netlist = (
                f"<export><components>{components}</components><libparts>{libparts}</libparts>"
                f"<nets>{target_net}</nets></export>"
            )
            path = native.parent / "netlist.xml"
            path.write_text(netlist, encoding="utf-8")
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:
            for fault in (True, False):
                write_netlist(fault=fault)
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
                findings = tuple(
                    item for item in mcp.findings if item.rule_id == UNANCHORED_RULE_ID
                )
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertEqual(findings[0].evidence["assigned_net"], ("VBUS",))
                    self.assertEqual(findings[0].evidence["open_peer_pins"], ("J2.1",))
                    self.assertEqual(findings[0].evidence["comparison_anchor"], ("none",))


@pytest.mark.design_lint_rule(rule_id=UNANCHORED_RULE_ID)
def test_unanchored_generic_power_input_open_outlier_matches_between_cli_and_mcp() -> None:
    run_mcp_parity(
        _UnanchoredPowerInputOpenOutlierParityCases,
        "_case_unanchored_generic_power_input_open_outlier_matches_between_cli_and_mcp",
    )
