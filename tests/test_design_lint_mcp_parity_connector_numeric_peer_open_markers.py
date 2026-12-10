"""CLI/MCP parity for schematic marker context on connector peer findings."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride, ValidationSummary
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.validate import hashes
from tests.design_lint_connector_numeric_peer_open_parity import (
    numeric_peer_open_netlist_xml,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.schematic_lint,
]

RULE_ID = "connector.generic_peer_pin_open_outlier"


def test_source_bound_no_connect_marker_evidence_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic parity fixture enables numeric connector peer review",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Synthetic parity fixture enables source-bound schematic evidence",
            ),
        )
    )
    root, native = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_kind=ProjectKind.SCHEMATIC,
    )
    manifest = read_model(native, ValidationSummary)
    schematic_path = root / "projects/controller/kicad/controller.kicad_sch"
    fixture_path = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-numeric-peer-open-native/no-connect-ambiguity.kicad_sch"
    )
    schematic_source = fixture_path.read_bytes().replace(
        b"synthetic-peer-pin-assignment", b"controller"
    )
    schematic_path.write_bytes(schematic_source)
    current_source_hashes = hashes(root, ("projects/controller/kicad",))
    checks = dict(manifest.checks)
    for check_name in ("source_scope", "source_unchanged"):
        checks[check_name] = checks[check_name].model_copy(
            update={"source_hashes": current_source_hashes}
        )
    manifest = manifest.model_copy(update={"checks": checks})
    write_model(native, manifest)
    netlist = native.parent / "netlist.xml"
    netlist.write_text(numeric_peer_open_netlist_xml(fault=True), encoding="utf-8")
    write_model(
        native,
        manifest.model_copy(
            update={
                "artifacts_sha256": {
                    **manifest.artifacts_sha256,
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

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1, 2}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    (finding,) = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert cli.status == "REVIEW", cli.issues
    assert finding.disposition == "OPEN"
    marker_evidence = finding.evidence["schematic_no_connect_markers"]
    assert len(marker_evidence) == 1
    marker_prefix = "J2.1: KiCad no_connect marker c0000000-0000-4000-8000-000000000001"
    assert marker_prefix in marker_evidence[0]
    assert "kicad/controller.kicad_sch" in marker_evidence[0]
    assert "sheet instance /00000000-0000-4000-8000-000000000001" in marker_evidence[0]
    assert f"SHA-256 {digest(schematic_path)}" in marker_evidence[0]
