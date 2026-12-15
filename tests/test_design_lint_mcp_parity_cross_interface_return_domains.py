"""CLI and MCP parity for cross-interface connector return-domain review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectManifest,
    ValidationSummary,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_return_domains import connector_return_domains
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

RULE_ID = "connector.return_domains_across_interfaces"
pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_cross_interface_return_review_matches_cli_and_mcp(tmp_path: Path) -> None:
    unrelated_rules = (
        ("pcb.schematic_component_inventory", "Synthetic input has no PCB snapshot."),
        ("pcb.schematic_pcb_dnp_mismatch", "Synthetic input has no PCB snapshot."),
        ("pcb.schematic_pcb_value_mismatch", "Synthetic input has no PCB snapshot."),
        ("pcb.schematic_pcb_pad_net_mismatch", "Synthetic input has no PCB snapshot."),
    )
    policy = DesignLintPolicy(
        rules=(
            *(
                DesignLintRuleOverride(rule_id=rule, mode="off", reason=reason)
                for rule, reason in unrelated_rules
            ),
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic parity project opts into cross-interface return review.",
            ),
        )
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    summary = read_model(summary_path, ValidationSummary)
    netlist_path = summary_path.parent / "netlist.xml"

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for observed, expected_candidate_count in (
        (connector_return_domains(), 1),
        (connector_return_domains(return_nets=("GND", "GND", "GND")), 0),
    ):
        write_model(manifest_path, manifest)
        netlist_path.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist_path),
                    }
                }
            ),
        )
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli_report = DesignLintReport.model_validate_json(process.stdout)
        mcp_report = asyncio.run(inspect_mcp())

        assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
        findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
        assert len(findings) == expected_candidate_count
        if findings:
            assert findings[0].evidence == {
                "RS485_RETURN": ("J3.1",),
                "UART_0V": ("J2.1",),
                "USB_GND": ("J1.1",),
            }
