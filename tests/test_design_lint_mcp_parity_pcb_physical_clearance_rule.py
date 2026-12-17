"""CLI/MCP parity for source-bound physical_clearance rule coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_project_inspection import (
    inspect_design_lint_summary,
)
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_models import (
    PcbPhysicalClearanceRuleMap,
)
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

RULE_ID = "pcb.physical_clearance_rule_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-physical-clearance-rule"
POLICY = DesignLintPolicy(
    pcb_physical_clearance_rule_map=PcbPhysicalClearanceRuleMap(
        basis="Synthetic reviewed physical_clearance distance capability",
        rule_name="SYNTHETIC_PHYSICAL_CLEARANCE",
        minimum_clearance_nm=300_000,
    )
)
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _project(tmp_path: Path, rule_file: str | None):
    return synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(POLICY),
        custom_rules_source=(
            None if rule_file is None else (FIXTURES / rule_file).read_text(encoding="utf-8")
        ),
        project_settings_source=(FIXTURES / "board.kicad_pro").read_text(encoding="utf-8"),
        pcb_source=(FIXTURES / "board.kicad_pcb").read_text(encoding="utf-8"),
        include_drc_evidence=True,
    )


def test_underconfigured_rule_evidence_matches_cli_and_mcp(tmp_path: Path) -> None:
    root, native = _project(tmp_path, "weaker.kicad_dru")
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli_report = parse_model_text(process.stdout, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    findings = tuple(item for item in mcp_report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1, "Missing physical_clearance finding"
    assert findings[0].mode == "review"
    assert findings[0].disposition == "OPEN"
    assert findings[0].evidence["rules_path"] == ("projects/controller/kicad/controller.kicad_dru",)
    assert findings[0].evidence["minimum_clearance_nm"] == ("300000",)
    assert findings[0].evidence["rule_name"] == ("SYNTHETIC_PHYSICAL_CLEARANCE",)
    assert findings[0].evidence["coverage_issue"]


def test_missing_custom_rule_remains_incomplete(
    tmp_path: Path,
) -> None:
    root, native = _project(tmp_path, None)

    report = inspect_design_lint_summary(root, "controller", native)

    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    assert "exactly one physical_clearance constraint" in findings[0].message
    assert findings[0].evidence["rules_sha256"] == ("ABSENT",)


def test_equal_or_stricter_custom_rule_clears_finding(tmp_path: Path) -> None:
    root, native = _project(tmp_path, "boundary.kicad_dru")

    report = inspect_design_lint_summary(root, "controller", native)

    assert not any(item.rule_id == RULE_ID for item in report.findings)
