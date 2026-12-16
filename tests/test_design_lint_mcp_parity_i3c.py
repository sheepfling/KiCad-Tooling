"""CLI/MCP parity for source-bound I3C shared-bus reference review."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="bus.i3c_peer_reference_review"),
]

from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.i3c_peer_reference_support import i3c_peer_netlist
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity


class _DesignLintMcpParityI3cCases(McpParityHarness):
    async def _case_test_i3c_peer_reference_cli_mcp_parity(self) -> None:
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
                                    rule_id="component.unconnected_shield_pin",
                                    mode="off",
                                    reason="Synthetic I3C reference parity fixture leaves shield pins unassigned",
                                ),
                            ),
                        }
                    )
                }
            ),
        )
        native = self.native_evidence()
        netlist_path = native.parent / "netlist.xml"

        async with Client(create_server(self.root), mode="legacy") as client:
            for references, expected_review in (
                ({"U1": "GND_A", "U2": "GND_B"}, True),
                ({"U1": "GND", "U2": "GND"}, False),
            ):
                with self.subTest(expected_review=expected_review):
                    netlist_path.write_text(
                        peer_pin_netlist_xml(i3c_peer_netlist(reference_nets=references)),
                        encoding="utf-8",
                    )
                    self.rehash_native_netlist(native)
                    process = await self.cli_process(
                        "kicad_tooling.design_lint",
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                    )
                    self.assertEqual(
                        process.returncode,
                        int(expected_review),
                        process.stderr + process.stdout,
                    )
                    self.assertTrue(process.stdout, process.stderr)
                    cli = DesignLintReport.model_validate_json(process.stdout)
                    mcp = await self.call(
                        client,
                        "inspect_design_lint",
                        DesignLintReport,
                        {
                            "project_id": "controller",
                            "native_summary": native.relative_to(self.root).as_posix(),
                        },
                    )
                    rule = "bus.i3c_peer_reference_review"
                    cli_findings = tuple(item for item in cli.findings if item.rule_id == rule)
                    mcp_findings = tuple(item for item in mcp.findings if item.rule_id == rule)
                    self.assertEqual(cli.status, mcp.status)
                    self.assertEqual(cli_findings, mcp_findings)
                    self.assertEqual(
                        cli.i3c_peer_reference_coverage, mcp.i3c_peer_reference_coverage
                    )
                    self.assertEqual(len(mcp_findings), int(expected_review))
                    self.assertEqual(
                        mcp.i3c_peer_reference_coverage.candidate_group_count,
                        int(expected_review),
                    )


def test_i3c_peer_reference_cli_mcp_parity() -> None:
    run_mcp_parity(
        _DesignLintMcpParityI3cCases,
        "_case_test_i3c_peer_reference_cli_mcp_parity",
    )
