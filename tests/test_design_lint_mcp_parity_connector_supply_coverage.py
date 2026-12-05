"""CLI and MCP share the connector-supply coverage configuration review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInventoryReview,
    InterfacesCatalog,
    NetlistContract,
    ProjectManifest,
)
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "power.connector_supply_coverage_unconfigured"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_power_connector_supply_coverage_review.py#"
    "connector_supply_coverage_configuration_candidates"
)


def _observed_netlist() -> NetlistContract:
    base = connector_supply_role_netlist()
    return base.model_copy(
        update={
            "components": {
                "J1": ComponentContract(
                    value="Synthetic USB supply contact", footprint="Synthetic:UsbPort"
                ),
                "J2": ComponentContract(
                    value="Synthetic serial supply contact", footprint="Synthetic:SerialPort"
                ),
            }
        }
    )


def _install_connector_reviews(root: Path) -> Path:
    interfaces = connector_supply_role_catalog()
    catalog_path = root / "catalog/interfaces.json"
    write_model(
        catalog_path,
        InterfacesCatalog(
            schema_version="1",
            interfaces=tuple(sorted(interfaces.values(), key=lambda item: item.id)),
        ),
    )
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(sorted(interfaces)),
                "connector_reviews": connector_supply_role_reviews(),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review covers both connector supply contacts"
                ),
            }
        ),
    )
    return catalog_path


def _inspect_mcp(root: Path, native: Path) -> DesignLintReport:
    async def inspect() -> DesignLintReport:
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

    return asyncio.run(inspect())


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_connector_power_contract_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    catalog_path = _install_connector_reviews(root)
    observed = _observed_netlist()
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = _inspect_mcp(root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == "REVIEW"
    rule = next(item for item in cli.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.status == "COMPLETE"
    assert cli.connector_coverage.interface_catalog_sha256 == digest(catalog_path)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert tuple(item.subject for item in findings) == (
        "J1: connector supply coverage is not configured",
        "J2: connector supply coverage is not configured",
    )
    assert all(item.mode == "review" for item in findings)
    assert all(
        item.evidence["interface_catalog_sha256"] == (digest(catalog_path),) for item in findings
    )
    assert all(
        item.evidence["native_netlist_sha256"] == (digest(native.parent / "netlist.xml"),)
        for item in findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_turn_off_connector_supply_configuration_prompt(tmp_path: Path) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic valid control intentionally disables the review prompt",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_connector_reviews(root)
    install_synthetic_netlist(native, contract_netlist_xml(_observed_netlist()))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = _inspect_mcp(root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)
