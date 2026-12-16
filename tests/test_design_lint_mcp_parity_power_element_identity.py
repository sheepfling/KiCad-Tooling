"""CLI/MCP parity for source-mapped mapped power element identity review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
)
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE_ID = "power.mapped_series_path_mismatch"
IMPLEMENTATION_OWNER = "kicad_tooling/hwrepo/power_paths.py#power_path_mismatches"

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "changed",
    (pytest.param(False, id="identity-control"), pytest.param(True, id="changed-part")),
)
def test_power_element_identity_matches_between_cli_and_mcp(tmp_path: Path, changed: bool) -> None:
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(update={"value": "Ferrite bead", "part_id": "BEAD-001"})
    path_map = path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    policy = parity_design_lint_policy(DesignLintPolicy(power_path_map=path_map))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    observed = power_path_netlist()
    bead = observed.components["FB1"].model_copy(
        update={"part_id": "BEAD-002" if changed else "BEAD-001"}
    )
    observed = observed.model_copy(update={"components": {**observed.components, "FB1": bead}})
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
    if not changed:
        assert findings == ()
        return
    (finding,) = findings
    assert finding.mode == "review"
    assert "FB1 PART_ID is BEAD-002; expected BEAD-001" in finding.evidence["issues"]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("changed", (False, True), ids=("value-control", "changed-load-value"))
def test_endpoint_value_matches_between_cli_and_mcp(tmp_path: Path, changed: bool) -> None:
    path_map = power_path_map()
    path = path_map.paths[0]
    endpoint = path.end.model_copy(
        update={"value": "Other controller" if changed else "Synthetic controller"}
    )
    path_map = path_map.model_copy(update={"paths": (path.model_copy(update={"end": endpoint}),)})
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy(power_path_map=path_map))
    )
    install_synthetic_netlist(native, contract_netlist_xml(power_path_netlist()))
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(
        asyncio.run(inspect_mcp())
    )
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(changed)
    if changed:
        assert (
            "U1 value is Synthetic controller; expected Other controller"
            in findings[0].evidence["issues"]
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("changed", (False, True), ids=("signature-control", "changed-function"))
def test_element_signature_matches_between_cli_and_mcp(tmp_path: Path, changed: bool) -> None:
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(update={"side_a_function": "K" if changed else "A"})
    path_map = path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy(power_path_map=path_map))
    )
    observed = power_path_netlist().model_copy(update={"pin_functions": {"FB1.1": "A"}})
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(
        asyncio.run(inspect_mcp())
    )
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(changed)
    if changed:
        assert "FB1.1 native pin function is A; expected K" in findings[0].evidence["issues"]
