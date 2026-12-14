"""CLI/MCP parity for unanchored partial-open power-output peer review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_partial_open_part_id_peer_netlist,
)
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE_ID = "connector.generic_peer_power_output_open_outlier_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_partial_open_power_output_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic parity project reviews unanchored peer context",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_output",
                    mode="off",
                    reason="Synthetic parity isolates the grouped review cue",
                ),
            )
        )
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)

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

    fault = generic_partial_open_part_id_peer_netlist(
        target_pin_type="power_out",
        anchor_nets=(),
    )
    control = generic_partial_open_part_id_peer_netlist(
        assigned_references=("J1", "J2", "J3", "J4"),
        target_pin_type="power_out",
        anchor_nets=(),
    )
    for name, observed, expected_count in (
        ("unanchored-partial-open-fault", fault, 1),
        ("unanchored-all-assigned-control", control, 0),
    ):
        install_synthetic_netlist(summary_path, peer_pin_netlist_xml(observed))
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli_report = DesignLintReport.model_validate_json(process.stdout)
        mcp_report = asyncio.run(inspect_mcp())
        cli_findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
        mcp_findings = tuple(item for item in mcp_report.findings if item.rule_id == RULE_ID)

        assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report), (
            name
        )
        assert cli_findings == mcp_findings, name
        assert len(cli_findings) == expected_count, name
