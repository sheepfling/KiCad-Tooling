"""CLI and MCP preserve reviewed all-of join findings."""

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
from tests.power_sequence_join_support import join_deadline_data, join_netlist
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
    ("field", "deadline", "fails"),
    (
        ("latest_enable_ms", 1.89, True),
        ("latest_enable_ms", 1.9, False),
        ("output_valid_earliest_ms", 0.91, True),
        ("output_valid_latest_ms", 2.2, False),
        ("output_valid_latest_ms", 2.19, True),
    ),
)
def test_join_deadline_cli_mcp(tmp_path: Path, field: str, deadline: float, fails: bool) -> None:
    data = join_deadline_data()
    data["join_deadlines"][0].update(
        output_settling_min_ms=0.1,
        output_settling_max_ms=0.3,
        output_valid_earliest_ms=0.9,
        output_valid_latest_ms=2.2,
        output_valid_basis="Synthetic",
    )
    data["join_deadlines"][0][field] = deadline
    if field == "output_valid_latest_ms":
        data["join_deadlines"][0]["propagation"] = {
            "minimum_ms": 0.1,
            "maximum_ms": 0.2,
            "basis": "Synthetic control",
        }
        data["join_deadlines"][0]["latest_enable_ms"] = 2.1
        data["join_deadlines"][0]["output_valid_latest_ms"] = 2.4 if deadline == 2.2 else 2.39
        data["join_deadlines"][0]["output_valid_earliest_ms"] = 1.0
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(join_netlist()))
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
        assert any("all-of" in issue for issue in findings[0].evidence["issues"])
