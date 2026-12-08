"""CLI and MCP parity for source-bound solder-mask web requirement coverage."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling import design_lint as design_lint_cli
from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    RULE_ID,
    UNCONFIGURED_RULE_ID,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_solder_mask_web_coverage_matches_cli_and_mcp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    policy = DesignLintPolicy(
        pcb_solder_mask_web_map=PcbSolderMaskWebMap(
            basis="Synthetic approved fabrication minimum",
            minimum_web_um=100,
        ),
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Exercise configured source coverage across both surfaces",
            ),
        ),
    )
    board = (
        "(kicad_pcb (version 20241229) (generator pcbnew) (setup (solder_mask_min_width 0.05)))\n"
    )
    root, summary = synthetic_design_lint_project(tmp_path, policy, board_source=board)
    summary_relative = summary.relative_to(root).as_posix()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-team-design-lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            summary_relative,
            "--format",
            "json",
        ],
    )

    assert design_lint_cli.main() == 1
    cli_report = parse_model_text(capsys.readouterr().out, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": summary_relative},
            )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    findings = tuple(item for item in mcp_report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    (finding,) = findings
    assert finding.mode == "review" and finding.disposition == "OPEN"
    assert finding.evidence["configured_minimum_web_nm"] == ("50000",)
    assert finding.evidence["required_minimum_web_nm"] == ("100000",)


@pytest.mark.design_lint_rule(rule_id=UNCONFIGURED_RULE_ID)
def test_missing_solder_mask_web_decision_matches_cli_and_mcp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    policy = DesignLintPolicy()
    board = "(kicad_pcb (version 20241229) (generator pcbnew))\n"
    root, summary = synthetic_design_lint_project(tmp_path, policy, board_source=board)
    summary_relative = summary.relative_to(root).as_posix()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-team-design-lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            summary_relative,
            "--format",
            "json",
        ],
    )

    assert design_lint_cli.main() == 1
    cli_report = parse_model_text(capsys.readouterr().out, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": summary_relative},
            )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    findings = tuple(item for item in mcp_report.findings if item.rule_id == UNCONFIGURED_RULE_ID)
    assert len(findings) == 1
    (finding,) = findings
    assert finding.mode == "review" and finding.disposition == "OPEN"
    assert finding.evidence["board_sha256"]
    assert finding.evidence["required_minimum_web_nm"] == ("<missing>",)
