"""CLI and MCP share fitted IC supply-range configuration prompts."""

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
from tests.design_lint_fixtures.component_supply_voltage_ranges import (
    supply_range_map_coverage_netlist,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt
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

RULE_ID = "power.component_supply_range_map_unconfigured"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_supply_range_configuration_review_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    policy = parity_design_lint_policy(DesignLintPolicy())
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(supply_range_map_coverage_netlist()))
    install_source_bound_drc_receipt(root, native)

    cli = _inspect_cli(tmp_path, root, native)
    mcp = asyncio.run(_inspect_mcp(root, native))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == mcp.status == "REVIEW"
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert tuple(item.evidence["reference"] for item in findings) == (("U1",), ("U3",))
    assert all(item.mode == "review" for item in findings)
    assert all(
        item.evidence["design_lint_policy_path"][0].endswith(
            "projects/controller/tests/contract.json"
        )
        for item in findings
    )
    assert all(len(item.evidence["design_lint_policy_sha256"][0]) == 64 for item in findings)
    assert all(len(item.evidence["native_netlist_sha256"][0]) == 64 for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_turn_off_supply_range_configuration_prompt(tmp_path: Path) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic control explicitly defers voltage-range mapping",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(supply_range_map_coverage_netlist()))
    install_source_bound_drc_receipt(root, native)

    cli = _inspect_cli(tmp_path, root, native)
    mcp = asyncio.run(_inspect_mcp(root, native))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)


def _inspect_cli(base: Path, root: Path, native: Path) -> DesignLintReport:
    process = run_design_lint_cli(base, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    return DesignLintReport.model_validate_json(process.stdout)


async def _inspect_mcp(root: Path, native: Path) -> DesignLintReport:
    async with Client(create_server(root), mode="legacy") as client:
        result = await client.call_tool(
            "inspect_design_lint",
            {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
        )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReport.model_validate_json(json.dumps(result.structured_content))
