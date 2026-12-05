"""CLI/MCP parity for SPI chip-select pull-up path coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from kicad_tooling.hwrepo.spi_chip_select_bias_models import SpiChipSelectPullupAnalysis
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.buses import spi_active_low_select_netlist
from tests.electrical_spi_support import spi_chip_select_pullup_analysis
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

RULE_ID = "bus.spi_chip_select_pullup_contract_coverage"


def _write_electrical_contract(root: Path, spi_section) -> Path:
    checks_path = root / "projects/controller/tests/contract.json"
    project_test = read_model(checks_path, ProjectTestContract)
    electrical_path = checks_path.parent / "electrical.json"
    write_model(
        checks_path, project_test.model_copy(update={"electrical": "tests/electrical.json"})
    )
    write_model(
        electrical_path,
        ElectricalAnalysisContract(
            project_id="controller",
            ngspice_version="not run by synthetic parity fixture",
            grounding=AnalysisPending(reason="Synthetic grounding scope is pending."),
            power=AnalysisPending(reason="Synthetic power scope is pending."),
            high_frequency=AnalysisPending(reason="Synthetic high-frequency scope is pending."),
            spi=spi_section,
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
def test_spi_chip_select_pullup_coverage_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
    )
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    install_synthetic_netlist(native, peer_pin_netlist_xml(observed))
    install_source_bound_drc_receipt(root, native)

    exact = spi_chip_select_pullup_analysis()
    uncovered = exact.model_copy(update={"chip_select_pullups": None})
    pending = exact.model_copy(
        update={
            "chip_select_pullups": AnalysisPending(
                reason="Review reset-time SPI chip-select bias requirements."
            )
        }
    )
    not_applicable = exact.model_copy(
        update={
            "chip_select_pullups": AnalysisNotApplicable(
                mode="not_applicable", reason="External pull-ups are outside this fixture scope."
            )
        }
    )
    exact_coverage = exact.chip_select_pullups
    assert isinstance(exact_coverage, SpiChipSelectPullupAnalysis)
    requirement = exact_coverage.requirements[0]
    mismatched = exact.model_copy(
        update={
            "chip_select_pullups": exact_coverage.model_copy(
                update={
                    "requirements": (
                        requirement.model_copy(
                            update={
                                "minimum_resistance_ohms": 20_000,
                                "maximum_resistance_ohms": 30_000,
                            }
                        ),
                    )
                }
            )
        }
    )
    cases = (
        (None, True),
        (pending, True),
        (uncovered, True),
        (exact, False),
        (not_applicable, False),
        (mismatched, True),
    )

    for spi_section, expect_finding in cases:
        electrical_path = _write_electrical_contract(root, spi_section)
        process = run_design_lint_cli(tmp_path, root, native)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = _inspect_mcp(root, native)

        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        assert len(findings) == int(expect_finding)
        if expect_finding:
            assert findings[0].mode == "review"
            assert findings[0].evidence["native_netlist_sha256"]
            assert findings[0].evidence["electrical_requirements_path"] == (
                electrical_path.relative_to(root).as_posix(),
            )
