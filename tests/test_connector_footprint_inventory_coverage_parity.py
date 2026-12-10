"""CLI/MCP parity for footprint-discovered connector inventory candidates."""

from __future__ import annotations

import asyncio
import json

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
    ProjectManifest,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def test_footprint_discovered_connector_inventory_matches_cli_and_mcp(tmp_path) -> None:
    root, native = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review covers the complete schematic inventory"
                )
            }
        ),
    )
    observed = NetlistContract(
        components={
            "A7": ComponentContract(
                value="Synthetic external port",
                footprint="Connector_USB:USB_C_Receptacle_USB2.0_16P",
            ),
            "J8": ComponentContract(
                value="Synthetic terminal block",
                footprint=(
                    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
                ),
            ),
            "TP1": ComponentContract(
                value="Synthetic test pad",
                footprint="TestPoint:TestPoint_Pad_D1.0mm",
            ),
        },
        nets={"DATA": ("A7.1",)},
        component_symbols={
            "A7": "Vendor:CustomPort",
            "J8": "Vendor:TerminalPort",
            "TP1": "Vendor:TestPad",
        },
        pin_functions={"A7.1": "DATA", "A7.2": "Pin_2"},
        pin_electrical_types={"A7.1": "passive", "A7.2": "power_in"},
        component_pin_numbers={"A7": ("1", "2"), "J8": ("1", "2"), "TP1": ("1",)},
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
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

    assert cli_report == mcp_report
    assert cli_report.connector_coverage is not None
    assert cli_report.connector_coverage.status == "UNDECLARED"
    assert tuple(entry.reference for entry in cli_report.connector_coverage.entries) == ("A7", "J8")
    evidence = cli_report.connector_coverage.entries[0].footprint_candidate_evidence
    assert evidence is not None
    assert evidence.library == "Connector_USB"
    assert evidence.footprint == "USB_C_Receptacle_USB2.0_16P"
    terminal_block_evidence = cli_report.connector_coverage.entries[1].footprint_candidate_evidence
    assert terminal_block_evidence is not None
    assert terminal_block_evidence.library == "TerminalBlock_Phoenix"
    assert (
        terminal_block_evidence.footprint
        == "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
    )
    localized = next(
        item
        for item in cli_report.findings
        if item.rule_id == "connector.footprint_only_unconnected_power_input"
    )
    assert localized.subject.startswith("A7.2:")
    assert localized.evidence["candidate_footprint"] == (
        "Connector_USB:USB_C_Receptacle_USB2.0_16P",
    )

    connected_control = observed.model_copy(
        update={"nets": {"DATA": ("A7.1",), "CONTROL": ("A7.2",)}}
    )
    install_synthetic_netlist(native, contract_netlist_xml(connected_control))
    control_process = run_design_lint_cli(tmp_path, root, native)
    assert control_process.returncode == 1, control_process.stderr + control_process.stdout
    control_cli_report = DesignLintReport.model_validate_json(control_process.stdout)
    control_mcp_report = asyncio.run(inspect_mcp())

    assert control_cli_report == control_mcp_report
    assert not any(
        item.rule_id == "connector.footprint_only_unconnected_power_input"
        for item in control_cli_report.findings
    )
