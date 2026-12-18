"""CLI and MCP agree when a connector requires explicit mapped roles."""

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

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_required_roles_match_cli_and_mcp(tmp_path: Path) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    catalog = read_model(FIXTURES / "interfaces.json", InterfacesCatalog)
    reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")
    summary = read_model(summary_path, ValidationSummary)
    netlist = summary_path.parent / "netlist.xml"
    netlist.write_bytes(connector_return_netlist_xml(split_return=False))
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)}
            }
        ),
    )

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for required in (False, True):
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "interfaces": tuple(item.id for item in catalog.interfaces),
                    "connector_reviews": tuple(
                        review.model_copy(update={"require_mapped_roles": required})
                        for review in reviews.connector_reviews
                    ),
                    "connector_inventory_review": reviews.inventory_review,
                }
            ),
        )
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(inspect())
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        assert cli.connector_coverage is not None
        assert cli.connector_coverage.status == "COMPLETE"

    first = catalog.interfaces[0]
    unclassified = first.model_copy(
        update={"pins": (first.pins[0].model_copy(update={"role": None}), *first.pins[1:])}
    )
    write_model(
        root / "catalog/interfaces.json",
        catalog.model_copy(update={"interfaces": (unclassified, *catalog.interfaces[1:])}),
    )
    process = run_design_lint_cli(tmp_path, root, summary_path)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.status == "INCOMPLETE"
