"""CLI/MCP parity for the unconnected component shield-pin review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text, read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
    ValidationSummary,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


def test_component_shield_pin_review_cli_mcp_parity(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.schematic_component_inventory",
                mode="off",
                reason="Synthetic shield-pin parity case has no PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_pad_net_mismatch",
                mode="off",
                reason="Synthetic shield-pin parity case has no PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_dnp_mismatch",
                mode="off",
                reason="Synthetic shield-pin parity case has no PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_value_mismatch",
                mode="off",
                reason="Synthetic shield-pin parity case has no PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_value_property_conflict",
                mode="off",
                reason="Synthetic shield-pin parity case isolates the component heuristic",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_footprint_property_conflict",
                mode="off",
                reason="Synthetic shield-pin parity case isolates the component heuristic",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_description_property_conflict",
                mode="off",
                reason="Synthetic shield-pin parity case has unrelated template metadata",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_datasheet_property_conflict",
                mode="off",
                reason="Synthetic shield-pin parity case has unrelated template metadata",
            ),
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic component-only parity case contains no external connector"
                )
            }
        ),
    )
    netlist = native.parent / "netlist.xml"
    summary = read_model(native, ValidationSummary)

    def write_netlist(connected: bool) -> None:
        shield = '<net name="SHIELD_TEST"><node ref="U1" pin="1"/></net>' if connected else ""
        netlist.write_text(
            "<export><components>"
            '<comp ref="U1"><value>Synthetic shield interface</value>'
            "<footprint>Synthetic:Interface</footprint>"
            '<libsource lib="Synthetic" part="ShieldInterface"/>'
            "</comp></components><libparts>"
            '<libpart lib="Synthetic" part="ShieldInterface"><pins>'
            '<pin num="1" name="SHIELD" type="passive"/>'
            '<pin num="2" name="DATA" type="input"/>'
            "</pins></libpart></libparts><nets>"
            '<net name="SIGNAL"><node ref="U1" pin="2"/></net>'
            f"{shield}</nets></export>",
            encoding="utf-8",
        )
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

    for connected, expected_status, expected_rule_ids in (
        (False, "REVIEW", {"component.unconnected_shield_pin"}),
        (True, "PASS", set()),
    ):
        write_netlist(connected)
        process = run_design_lint_cli(tmp_path, root, native)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = parse_model_text(process.stdout, DesignLintReport)
        mcp = asyncio.run(inspect_mcp())

        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        assert cli.status == expected_status, (cli.issues, [item.rule_id for item in cli.findings])
        assert {item.rule_id for item in cli.findings} == expected_rule_ids
