"""CLI and MCP expose the same source-bound connector return coverage review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ConnectorInventoryReview,
    InterfacesCatalog,
    ProjectManifest,
)
from tests.design_lint_fixtures.connector_coverage import (
    db9_return_interface,
    db9_return_reviews,
)
from tests.design_lint_fixtures.connector_return_cases import return_case_contracts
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
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "returns.pcb_contract_unconfigured"
ELECTRICAL_PATH = "projects/controller/tests/electrical.json"


def _install_project_inputs(root: Path) -> Path:
    interface = db9_return_interface()
    catalog_path = root / "catalog/interfaces.json"
    write_model(
        catalog_path,
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_reviews": db9_return_reviews(),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic project review covers the four DB9 interfaces"
                ),
                "electrical": ELECTRICAL_PATH,
            }
        ),
    )
    electrical_path = root / ELECTRICAL_PATH
    electrical_path.parent.mkdir(parents=True, exist_ok=True)
    write_model(
        electrical_path,
        ElectricalAnalysisContract(
            project_id="controller",
            ngspice_version="synthetic-not-run",
            grounding=AnalysisPending(reason="Synthetic grounding review is pending"),
            power=AnalysisPending(reason="Synthetic power review is pending"),
            high_frequency=AnalysisPending(reason="Synthetic high-frequency review is pending"),
            pcb_return_paths=AnalysisPending(reason="Review DB9 PCB return domains"),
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


def _run_pair(
    tmp_path: Path,
    policy: DesignLintPolicy,
) -> tuple[DesignLintReport, DesignLintReport, str, str]:
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(policy),
    )
    catalog_path = _install_project_inputs(root)
    observed = return_case_contracts()["four-db9-fault"]
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    assert process.stdout, process.stderr
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = _inspect_mcp(root, native)
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.status == "COMPLETE"
    assert cli.connector_coverage.interface_catalog_sha256 == digest(catalog_path)
    return cli, mcp, digest(catalog_path), digest(native.parent / "netlist.xml")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_return_contract_prompt_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    cli, mcp, interface_sha256, netlist_sha256 = _run_pair(tmp_path, DesignLintPolicy())

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert tuple(item.subject for item in findings) == tuple(
        f"J{reference}: PCB return-path coverage is not configured" for reference in range(1, 5)
    )
    assert all(item.mode == "review" for item in findings)
    assert all(
        item.evidence["interface_catalog_path"] == ("catalog/interfaces.json",) for item in findings
    )
    assert all(
        item.evidence["interface_catalog_sha256"] == (interface_sha256,) for item in findings
    )
    assert all(item.evidence["native_netlist_sha256"] == (netlist_sha256,) for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_rule_off_override_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="off",
                reason="Synthetic project intentionally defers PCB return review",
            ),
        )
    )
    cli, mcp, _, _ = _run_pair(tmp_path, policy)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == 4
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)
