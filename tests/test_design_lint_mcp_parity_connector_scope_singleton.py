"""CLI/MCP parity for source-mapped connector comparison-scope review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInventoryReview
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
)
from tests.design_lint_fixtures.connector_coverage import connector_return_role_catalog
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.verify_connector_scope_singleton_gate_support import scope_singleton_case

RULE_ID = "connector.return_supply_scope_singleton"
IMPLEMENTATION_OWNER = "kicad_tooling/hwrepo/connector_scope_coverage_candidates.py#connector_scope_singleton_candidates"

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("shared_scope", "incomplete", "expected"),
    (
        pytest.param(False, False, True, id="singleton"),
        pytest.param(True, False, False, id="shared-control"),
        pytest.param(True, True, False, id="incomplete-control"),
    ),
)
def test_scope_singleton_matches_between_cli_and_mcp(
    tmp_path: Path, shared_scope: bool, incomplete: bool, expected: bool
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    observed, reviews = scope_singleton_case(shared_scope=shared_scope, incomplete=incomplete)
    catalog = connector_return_role_catalog()
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=tuple(catalog.values())),
    )
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(catalog),
                "connector_reviews": reviews,
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review covers all three ports"
                ),
            }
        ),
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli_report = DesignLintReport.model_validate_json(process.stdout)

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
    assert process.returncode == (0 if cli_report.status == "PASS" else 1)
    assert cli_report.rule_catalog is not None
    catalog_rule = next(rule for rule in cli_report.rule_catalog.rules if rule.rule_id == RULE_ID)
    assert catalog_rule.implementation_owner == IMPLEMENTATION_OWNER

    findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
    assert cli_report.connector_coverage is not None
    assert cli_report.connector_coverage.status == "COMPLETE"
    assert len(findings) == int(expected)
    if expected:
        (finding,) = findings
        assert (finding.mode, finding.disposition) == ("review", "OPEN")
        assert finding.evidence["isolated_references"] == ("J2",)
