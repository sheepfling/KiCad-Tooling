"""CLI and MCP agree on ordered power sequence path deadlines."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.power_sequence_path_support import path_deadline_data, path_netlist
from tests.power_sequence_support import RULE_ID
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


@pytest.mark.parametrize(
    ("field", "deadline", "fails", "issue"),
    (
        ("latest_enable_ms", 1.69, True, "path deadline"),
        ("latest_enable_ms", 1.7, False, ""),
        ("earliest_enable_ms", 0.71, True, "earliest final enable"),
        ("earliest_enable_ms", 0.7, False, ""),
    ),
)
def test_path_deadline_cli_mcp_parity(
    tmp_path: Path, field: str, deadline: float, fails: bool, issue: str
) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0][field] = deadline
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(path_netlist()))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect() -> DesignLintReport:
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
        assert any(issue in message for message in findings[0].evidence["issues"])


@pytest.mark.parametrize(
    ("deadline", "minimum", "fails"),
    (
        (1.99, 0.8, True),
        (2.0, 0.8, False),
        (2.0, 0.81, True),
    ),
)
def test_output_deadline_cli_mcp_parity(
    tmp_path: Path, deadline: float, minimum: float, fails: bool
) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0].update(
        final_output_valid_max_after_enable_ms=0.3,
        output_valid_deadline_ms=deadline,
        output_valid_basis="Synthetic final-stage settling bound",
        final_output_valid_min_after_enable_ms=0.1,
        earliest_output_valid_ms=minimum,
        earliest_output_valid_basis="Synthetic minimum settling",
    )
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(path_netlist()))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(asyncio.run(inspect()))
    findings = [item for item in cli.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any(
            "output-valid deadline" in issue or "earliest output valid" in issue
            for issue in findings[0].evidence["issues"]
        )
