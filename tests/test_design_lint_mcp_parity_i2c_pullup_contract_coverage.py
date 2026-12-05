"""CLI/MCP parity for unconfigured I2C pull-up contract coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.design_lint_fixtures.i2c_arrays import array_netlist
from tests.electrical_i2c_support import (
    i2c_connector_series_pullup_netlist,
    i2c_pullup_requirement,
    i2c_series_pullup_netlist,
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
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "bus.i2c_pullup_contract_coverage"


def _write_electrical_contract(
    root: Path,
    *,
    requirement,
) -> Path:
    contract_path = root / "projects/controller/tests/contract.json"
    project_test = read_model(contract_path, ProjectTestContract)
    electrical_relative = "tests/electrical.json"
    electrical_path = contract_path.parent / "electrical.json"
    write_model(contract_path, project_test.model_copy(update={"electrical": electrical_relative}))
    write_model(
        electrical_path,
        ElectricalAnalysisContract(
            project_id="controller",
            ngspice_version="not run by synthetic parity fixture",
            grounding=AnalysisPending(reason="Synthetic grounding scope is pending"),
            power=AnalysisPending(reason="Synthetic power scope is pending"),
            high_frequency=AnalysisPending(reason="Synthetic high-frequency scope is pending"),
            i2c_pullups=requirement,
        ),
    )
    return electrical_path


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
def test_unconfigured_pullup_contract_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    endpoint_cases = (
        ("controller", i2c_series_pullup_netlist()),
        ("connector-only", i2c_connector_series_pullup_netlist()),
        ("resistor-array", array_netlist()),
    )
    requirements = (
        (AnalysisPending(reason="Synthetic I2C pull-up review is pending"), True),
        (i2c_pullup_requirement(), False),
    )
    for endpoint_case, netlist in endpoint_cases:
        install_synthetic_netlist(native, contract_netlist_xml(netlist))
        for requirement, expect_finding in requirements:
            electrical_path = _write_electrical_contract(root, requirement=requirement)
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            mcp = _inspect_mcp(root, native)

            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
            assert len(findings) == int(expect_finding)
            if expect_finding:
                finding = findings[0]
                assert finding.mode == "review"
                assert finding.evidence["electrical_requirements_path"] == (
                    electrical_path.relative_to(root).as_posix(),
                )
                assert finding.evidence["electrical_requirements_sha256"] == (
                    digest(electrical_path),
                )
                assert finding.evidence["native_netlist_sha256"] == (
                    digest(native.parent / "netlist.xml"),
                )
                if endpoint_case == "connector-only":
                    assert finding.evidence["endpoint_pins"] == ("J1.1", "J1.2")
