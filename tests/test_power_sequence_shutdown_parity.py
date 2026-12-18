"""CLI and MCP agree on reviewed shutdown ordering."""

import asyncio
import json

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.power_sequence_support import RULE_ID, power_sequence_map, power_sequence_netlist
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize(("earliest", "fails"), ((0.29, True), (0.3, False)))
def test_shutdown_cli_mcp_parity(tmp_path, earliest, fails):
    data = power_sequence_map().model_dump()
    data["dependencies"][0]["shutdown_timing"] = {
        "predecessor_invalid_earliest_ms": earliest,
        "successor_safe_latest_ms": 0.2,
        "required_separation_ms": 0.1,
        "basis": "Synthetic common shutdown event",
    }
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(power_sequence_netlist()))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect():
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = [item for item in cli.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any("successor-safe" in issue for issue in findings[0].evidence["issues"])


@pytest.mark.parametrize(("deadline", "fails"), ((0.9, True), (1.0, False)))
def test_shutdown_deadline_cli_mcp_parity(tmp_path, deadline, fails):
    data = power_sequence_map().model_dump()
    data["dependencies"][0]["shutdown_timing"] = {
        "predecessor_invalid_earliest_ms": 0.3,
        "predecessor_invalid_latest_ms": 1.0,
        "predecessor_invalid_deadline_ms": deadline,
        "successor_safe_latest_ms": 0.2,
        "required_separation_ms": 0.1,
        "basis": "Synthetic common shutdown event",
    }
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(power_sequence_netlist()))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect():
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = [item for item in cli.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any("shutdown deadline" in issue for issue in findings[0].evidence["issues"])
