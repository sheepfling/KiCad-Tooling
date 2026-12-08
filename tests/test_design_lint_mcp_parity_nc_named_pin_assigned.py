"""CLI/MCP parity for NC-named pin assignment review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.nc_named_pin_assigned"),
]


def _netlist_xml(*, assigned: bool) -> str:
    nc_net = (
        '<net name="NC_ASSIGNED_TEST"><node ref="U1" pin="1" '
        'pinfunction="NC_1" pintype="passive"/></net>'
        if assigned
        else ""
    )
    return (
        '<export><components><comp ref="U1"><value>Synthetic component</value>'
        '<footprint>Synthetic:IC</footprint><libsource lib="Synthetic" part="TestDevice"/>'
        '</comp></components><libparts><libpart lib="Synthetic" part="TestDevice"><pins>'
        '<pin num="1" name="NC" type="passive"/>'
        '<pin num="2" name="SIGNAL" type="input"/>'
        "</pins></libpart></libparts><nets>"
        f"{nc_net}</nets></export>"
    )


def test_nc_named_pin_assignment_matches_cli_and_mcp(tmp_path: Path) -> None:
    asyncio.run(_exercise(tmp_path))


async def _exercise(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="component.nc_named_pin_assigned",
                mode="review",
                reason="Synthetic parity case opts into the NC-name review prompt",
            ),
        )
    )
    root, summary = synthetic_design_lint_project(tmp_path, policy)

    async with Client(create_server(root), mode="legacy") as client:

        async def compare() -> DesignLintReport:
            process = await asyncio.to_thread(
                run_design_lint_cli,
                tmp_path,
                root,
                summary,
            )
            cli = parse_model_text(process.stdout, DesignLintReport)
            assert process.returncode == (1 if cli.status != "PASS" else 0), process.stderr
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            return mcp

        install_synthetic_netlist(summary, _netlist_xml(assigned=True))
        fault = await compare()
        fault_findings = [
            item for item in fault.findings if item.rule_id == "component.nc_named_pin_assigned"
        ]
        assert len(fault_findings) == 1
        assert fault_findings[0].evidence["native_symbol_function"] == ("NC",)
        assert fault_findings[0].evidence["assigned_net"] == ("NC_ASSIGNED_TEST",)
        assert fault_findings[0].evidence["native_netlist_sha256"]

        install_synthetic_netlist(summary, _netlist_xml(assigned=False))
        control = await compare()
        assert not any(
            item.rule_id == "component.nc_named_pin_assigned" for item in control.findings
        )
