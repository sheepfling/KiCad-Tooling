"""Compare CLI and MCP for mapped connector endpoint review."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    InterfacesCatalog,
    ProjectManifest,
    ValidationSummary,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project
from tests.verify_connector_return_distribution_support import (
    FIXTURES,
    connector_return_netlist_xml,
)

RULE_ID = "connector.signal_board_side_endpoint_missing"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_signal_board_side_fault_and_control_match_cli_and_mcp(tmp_path: Path) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    catalog = read_model(FIXTURES / "interfaces.json", InterfacesCatalog)
    reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(item.id for item in catalog.interfaces),
                "connector_reviews": reviews.connector_reviews,
                "connector_inventory_review": reviews.inventory_review,
            }
        ),
    )
    summary = read_model(summary_path, ValidationSummary)
    netlist = summary_path.parent / "netlist.xml"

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

    for split in (False, True):
        import xml.etree.ElementTree as ET

        document = ET.fromstring(connector_return_netlist_xml(split_return=False))
        if split:
            nets = document.find("nets")
            original = next(net for net in nets if net.get("name") == "USB3_DP")
            endpoint = next(node for node in original if node.get("ref") == "U1")
            original.remove(endpoint)
            ET.SubElement(nets, "net", code="99", name="USB3_DP_BOARD").append(endpoint)
        netlist.write_bytes(ET.tostring(document))
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)}
                }
            ),
        )
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(inspect_mcp())
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        assert len(findings) == int(split)
        if split:
            assert findings[0].evidence["contact"] == ("J3.1",)
