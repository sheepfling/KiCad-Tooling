"""CLI/MCP parity for the unanchored generic power-output peer cue."""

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

RULE_ID = "connector.generic_peer_power_output_all_open_unanchored"


class _GenericPowerOutputUnanchoredParityCases(McpParityHarness):
    async def _case_unanchored_power_output_matches_between_cli_and_mcp(self) -> None:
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
                                    reason="Synthetic parity fixture reviews unanchored peers",
                                ),
                            )
                        }
                    )
                }
            ),
        )

        def write_netlist(*, connect_targets: bool) -> None:
            components = "".join(
                f'<comp ref="{reference}"><value>Synthetic generic power peer</value>'
                "<footprint>Synthetic:2Pin</footprint>"
                '<fields><field name="PART_ID">SYNTHETIC-GENERIC-POWER-001</field></fields>'
                f'<libsource lib="Synthetic" part="Port{alias}"/></comp>'
                for reference, alias in (("J1", "A"), ("J2", "B"))
            )
            libparts = "".join(
                f'<libpart lib="Synthetic" part="Port{alias}"><pins>'
                '<pin num="1" name="Pin_1" type="power_out"/>'
                '<pin num="2" name="Pin_2" type="passive"/>'
                "</pins></libpart>"
                for alias in ("A", "B")
            )
            target_net = (
                '<net name="VBUS"><node ref="J1" pin="1"/><node ref="J2" pin="1"/></net>'
                if connect_targets
                else ""
            )
            netlist = (
                f"<export><components>{components}</components><libparts>{libparts}</libparts>"
                f'<nets><net name="PORT_A"><node ref="J1" pin="2"/></net>'
                f'<net name="PORT_B"><node ref="J2" pin="2"/></net>{target_net}</nets></export>'
            )
            path = native.parent / "netlist.xml"
            path.write_text(netlist, encoding="utf-8")
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:
            for connect_targets in (False, True):
                write_netlist(connect_targets=connect_targets)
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
                self.assertEqual(len(findings), int(not connect_targets))
                if findings:
                    self.assertEqual(findings[0].evidence["J1.1"], ())
                    self.assertEqual(findings[0].evidence["J2.1"], ())
                    self.assertEqual(findings[0].evidence["comparison_anchor"], ("none",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_power_output_matches_between_cli_and_mcp() -> None:
    run_mcp_parity(
        _GenericPowerOutputUnanchoredParityCases,
        "_case_unanchored_power_output_matches_between_cli_and_mcp",
    )
