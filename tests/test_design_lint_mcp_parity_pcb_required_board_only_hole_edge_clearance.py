"""CLI/MCP parity for source-bound board-only NPTH edge-rule coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

RULE_ID = "pcb.required_board_only_hole_edge_clearance"
FIXTURES = (
    Path(__file__).parent / "fixtures/design_lint/pcb-required-board-only-hole-edge-clearance"
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_invalid_bound_finding_matches_cli_and_mcp(tmp_path: Path) -> None:
    requirements = PcbRequiredBoardOnlyReferenceMap(
        schema_version="4",
        basis="Approved synthetic mounting-hole drawing",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint="Synthetic:Mount_Hole",
                basis="H1 has an authored one millimeter edge gap",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id="mount-hole",
                        center_nm=(2_100_000, 25_000_000),
                        drill_diameter_nm=3_200_000,
                    ),
                ),
                npth_board_edge_clearance_rule_name="mount-hole-edge-minimum",
                npth_board_edge_clearance_minimum_nm=1_000_000,
            ),
        ),
    )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.schematic_component_inventory",
                mode="off",
                reason="Parity fixture isolates DRC rule coverage",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.required_board_only_reference",
                mode="off",
                reason="Parity fixture isolates DRC rule coverage",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_dnp_mismatch",
                mode="off",
                reason="Parity fixture isolates DRC rule coverage",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_pad_net_mismatch",
                mode="off",
                reason="Parity fixture isolates DRC rule coverage",
            ),
        ),
        pcb_required_board_only_reference_map=requirements,
    )
    rules = (
        (FIXTURES / "board.kicad_dru")
        .read_text(encoding="utf-8")
        .replace("(min 1mm)", "(min 0.9mm)")
    )
    root, native = synthetic_design_lint_project(
        tmp_path,
        policy,
        custom_rules_source=rules,
        board_source=(FIXTURES / "fault.kicad_pcb").read_text(encoding="utf-8"),
    )
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli_report = parse_model_text(process.stdout, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    finding = next(item for item in mcp_report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "block"
    assert finding.disposition == "OPEN"
    assert finding.evidence["expected_minimum_clearance_nm"] == ("1000000",)
    assert finding.evidence["drc_rules_sha256"] == (
        mcp_report.source_hashes["projects/controller/kicad/controller.kicad_dru"],
    )
