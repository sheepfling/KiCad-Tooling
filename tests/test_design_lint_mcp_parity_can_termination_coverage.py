"""CLI/MCP parity for source-bound CAN termination coverage review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.can_termination_models import (
    CanTerminationAnalysis,
    CanTerminationBusRequirement,
    CanTerminationEndpointRequirement,
    CanTerminationResistorRequirement,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures import can_peer_netlist
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt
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

RULE_ID = "bus.can_termination_contract_coverage"


def _exact_can_termination() -> CanTerminationAnalysis:
    return CanTerminationAnalysis(
        basis="Synthetic reviewed CAN bus topology",
        buses=(
            CanTerminationBusRequirement(
                id="fieldbus",
                basis="Synthetic CANH/CANL endpoint inventory",
                high_net="NET_A",
                low_net="NET_B",
                high_pins=("U1.1", "U2.1", "U3.1"),
                low_pins=("U1.2", "U2.2", "U3.2"),
                endpoints=(
                    CanTerminationEndpointRequirement(
                        id="local",
                        basis="Synthetic local direct termination",
                        topology="direct",
                        resistors=(
                            CanTerminationResistorRequirement(
                                reference="R1",
                                first_net="NET_A",
                                second_net="NET_B",
                                minimum_ohms=108,
                                maximum_ohms=132,
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


def _write_electrical_contract(root: Path, requirement) -> Path:
    checks_path = root / "projects/controller/tests/contract.json"
    project_test = read_model(checks_path, ProjectTestContract)
    relative = "tests/electrical.json"
    electrical_path = checks_path.parent / "electrical.json"
    write_model(checks_path, project_test.model_copy(update={"electrical": relative}))
    write_model(
        electrical_path,
        ElectricalAnalysisContract(
            project_id="controller",
            ngspice_version="not run by synthetic parity fixture",
            grounding=AnalysisPending(reason="Synthetic grounding scope is pending"),
            power=AnalysisPending(reason="Synthetic power scope is pending"),
            high_frequency=AnalysisPending(reason="Synthetic high-frequency scope is pending"),
            can_termination=requirement,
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
def test_can_termination_coverage_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
    )
    install_synthetic_netlist(native, peer_pin_netlist_xml(can_peer_netlist()))
    install_source_bound_drc_receipt(root, native)

    cases = (
        (AnalysisPending(reason="Review local and external CAN termination."), True),
        (_exact_can_termination(), False),
        (
            AnalysisNotApplicable(
                mode="not_applicable",
                reason="Synthetic control explicitly scopes CAN termination out.",
            ),
            False,
        ),
    )
    for requirement, expect_finding in cases:
        electrical_path = _write_electrical_contract(root, requirement)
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
            assert finding.evidence["electrical_requirements_sha256"] == (digest(electrical_path),)
            assert finding.evidence["native_netlist_sha256"] == (
                digest(native.parent / "netlist.xml"),
            )
            assert finding.evidence["electrical_requirements_decision"] == (
                "Review local and external CAN termination.",
            )
