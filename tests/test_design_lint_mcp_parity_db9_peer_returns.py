"""CLI/MCP parity for generic DB9 peer return assignments."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
    ProjectKind,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE_ID = "connector.peer_pin_assignment_divergence"
CONNECTORS = ("J1", "J2", "J3", "J4")
PIN_NUMBERS = tuple(str(number) for number in range(1, 10))
RETURN_PINS = ("7", "9")


def _db9_peer_netlist(*, split_returns: bool) -> NetlistContract:
    nets = {
        f"SIGNAL_{pin_number}": tuple(f"{reference}.{pin_number}" for reference in CONNECTORS)
        for pin_number in PIN_NUMBERS
        if pin_number not in RETURN_PINS
    }
    if split_returns:
        for index, reference in enumerate(CONNECTORS, start=1):
            nets[f"NODE_{index}"] = tuple(f"{reference}.{pin}" for pin in RETURN_PINS)
    else:
        nets["COMMON_REFERENCE"] = tuple(
            f"{reference}.{pin}" for reference in CONNECTORS for pin in RETURN_PINS
        )

    return NetlistContract(
        components={
            reference: ComponentContract(
                value="Synthetic DB9 interface",
                footprint="Synthetic:DB9",
            )
            for reference in CONNECTORS
        },
        nets=nets,
        component_symbols={reference: "Connector_Generic:Conn_01x09" for reference in CONNECTORS},
        component_pin_numbers={reference: PIN_NUMBERS for reference in CONNECTORS},
        pin_functions={
            f"{reference}.{pin_number}": f"Pin_{pin_number}"
            for reference in CONNECTORS
            for pin_number in PIN_NUMBERS
        },
    )


async def _inspect_mcp(root: Path, summary: Path) -> DesignLintReport:
    async with Client(create_server(root), mode="legacy") as client:
        result = await client.call_tool(
            "inspect_design_lint",
            {
                "project_id": "controller",
                "native_summary": summary.relative_to(root).as_posix(),
            },
        )
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return DesignLintReport.model_validate_json(json.dumps(result.structured_content))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_db9_peer_return_divergence_matches_cli_and_mcp_with_common_control(
    tmp_path: Path,
) -> None:
    root, summary = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_kind=ProjectKind.SCHEMATIC,
    )

    for split_returns in (True, False):
        install_synthetic_netlist(
            summary,
            contract_netlist_xml(_db9_peer_netlist(split_returns=split_returns)),
        )
        process = run_design_lint_cli(tmp_path, root, summary)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(_inspect_mcp(root, summary))

        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        assert cli.status in {"PASS", "REVIEW"}, cli.issues
        peer_findings = [item for item in cli.findings if item.rule_id == RULE_ID]
        if split_returns:
            assert {item.subject for item in peer_findings} == {
                "Connector_Generic:Conn_01x09 pin 7",
                "Connector_Generic:Conn_01x09 pin 9",
            }
            for finding in peer_findings:
                pin_number = finding.subject.rsplit(" ", maxsplit=1)[1]
                assert {
                    reference: finding.evidence[f"{reference}.{pin_number}"]
                    for reference in CONNECTORS
                } == {
                    reference: (f"NODE_{index}",)
                    for index, reference in enumerate(CONNECTORS, start=1)
                }
        else:
            assert peer_findings == []
