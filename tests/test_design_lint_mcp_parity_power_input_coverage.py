"""CLI and MCP report identical IC power-input coverage prompts."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintReport
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt
from tests.power_connectivity_ic_supply_support import ic_supply_netlist
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "power.ic_power_input_coverage_unconfigured"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_power_input_coverage_configuration_review_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    policy = parity_design_lint_policy(DesignLintPolicy())
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_ic_native_netlist(root, native)

    cli, mcp = _inspect_both_surfaces(tmp_path, root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == mcp.status == "REVIEW"
    cli_findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    mcp_findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
    assert len(cli_findings) == len(mcp_findings) == 2
    assert tuple(item.evidence["reference"] for item in cli_findings) == (
        ("U40",),
        ("U41",),
    )
    assert all(item.mode == "review" for item in cli_findings)
    assert all(
        item.evidence["native_power_input_pins"] in {("U40.1",), ("U41.1",)}
        for item in cli_findings
    )
    assert all(
        item.evidence["electrical_requirements_path"] == ("not-configured",)
        for item in cli_findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_turn_off_the_configuration_prompt(tmp_path: Path) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic valid control explicitly disables the heuristic",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_ic_native_netlist(root, native)

    cli, mcp = _inspect_both_surfaces(tmp_path, root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    cli_findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    mcp_findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
    assert len(cli_findings) == len(mcp_findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in cli_findings)


def _install_ic_native_netlist(root: Path, summary: Path) -> None:
    install_synthetic_netlist(summary, contract_netlist_xml(ic_supply_netlist()))
    install_source_bound_drc_receipt(root, summary)


def _inspect_both_surfaces(
    base: Path,
    root: Path,
    summary: Path,
) -> tuple[DesignLintReport, DesignLintReport]:
    process = run_design_lint_cli(base, root, summary)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect_mcp())
    return cli, mcp
