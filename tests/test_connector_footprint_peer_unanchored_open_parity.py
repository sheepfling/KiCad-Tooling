"""Keep unanchored connector open-peer findings aligned across CLI and MCP."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectManifest,
    ValidationSummary,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.connector_footprint_peer_support import (
    FOOTPRINT_UNANCHORED_OPEN_RULE_ID as RULE_ID,
)
from tests.connector_footprint_peer_support import (
    peer_netlist,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_open_rule_matches_cli_and_mcp(tmp_path: Path) -> None:
    off_rules = (
        "pcb.schematic_component_inventory",
        "pcb.schematic_pcb_dnp_mismatch",
        "pcb.schematic_pcb_value_mismatch",
        "pcb.schematic_pcb_pad_net_mismatch",
        "schematic.duplicate_value_property_conflict",
        "schematic.duplicate_footprint_property_conflict",
        "protection.unreviewed_interface_pin",
        "connector.footprint_peer_unanchored_scope_coverage_missing",
        "connector.footprint_peer_unanchored_scope_unreviewed",
        "connector.footprint_peer_pin_unanchored_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
    )
    policy = DesignLintPolicy(
        rules=(
            *(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="off",
                    reason="Synthetic parity fixture isolates the unanchored open-peer rule.",
                )
                for rule_id in off_rules
            ),
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic parity fixture opts into unanchored open-peer review.",
            ),
        )
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic parity fixture reviews both connector symbols."
                ),
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=reference,
                        disposition="not_applicable",
                        basis="Synthetic regression symbols are not board interfaces.",
                    )
                    for reference in ("J1", "J2")
                ),
            }
        ),
    )
    summary = read_model(summary_path, ValidationSummary)
    assert summary.project_id == "controller"

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for assignments, expected_count in (
        ((("PORT_A", "PORT_B"), ("DATA", None)), 1),
        ((("PORT_A", "PORT_B"), ("DATA", "DATA")), 0),
    ):
        observed = peer_netlist(assignments=assignments)
        install_synthetic_netlist(summary_path, peer_pin_netlist_xml(observed))
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli_report = DesignLintReport.model_validate_json(process.stdout)
        mcp_report = asyncio.run(inspect_mcp())

        assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
        findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
        assert len(findings) == expected_count
        if findings:
            assert findings[0].mode == "review"
            assert findings[0].evidence["common_anchor_pin_numbers"] == ()
