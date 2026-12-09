"""CLI/MCP parity for asymmetric RS-485 peer-assignment review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import TypeAlias

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport, ValidationSummary
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.rs485_peer_assignment import rs485_peer_assignment_netlist
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]

RULE_ID = "bus.rs485_peer_assignment_divergence"
Assignments: TypeAlias = tuple[tuple[str, str], ...]
CASES: tuple[tuple[str, Assignments, int], ...] = (
    (
        "split-complementary-line",
        (("SYNTHETIC_A", "SYNTHETIC_B"), ("SYNTHETIC_A", "SYNTHETIC_C")),
        1,
    ),
    (
        "common-pair",
        (("SYNTHETIC_A", "SYNTHETIC_B"), ("SYNTHETIC_A", "SYNTHETIC_B")),
        0,
    ),
    (
        "separate-pairs",
        (("SYNTHETIC_A", "SYNTHETIC_B"), ("SYNTHETIC_C", "SYNTHETIC_D")),
        0,
    ),
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rs485_peer_assignment_findings_match_cli_and_mcp(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    netlist = native.parent / "netlist.xml"
    summary = read_model(native, ValidationSummary)

    async def compare_surfaces() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            for _case, assignments, expected_count in CASES:
                observed = rs485_peer_assignment_netlist(assignments=assignments)
                netlist.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")
                write_model(
                    native,
                    summary.model_copy(
                        update={
                            "artifacts_sha256": {
                                **summary.artifacts_sha256,
                                "netlist.xml": digest(netlist),
                            }
                        }
                    ),
                )

                process = run_design_lint_cli(tmp_path, root, native)
                assert process.returncode in {0, 1}, process.stderr + process.stdout
                cli = DesignLintReport.model_validate_json(process.stdout)
                result = await client.call_tool(
                    "inspect_design_lint",
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(root).as_posix(),
                    },
                )
                assert not result.is_error, result.content
                assert result.structured_content is not None
                mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))

                assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
                assert sum(item.rule_id == RULE_ID for item in cli.findings) == expected_count

    asyncio.run(compare_surfaces())
