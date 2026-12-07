"""CLI/MCP parity for open named active component-pin review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_components_unreviewed_open_active_pin import RULE_ID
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
]


def _netlist_xml(*, assigned: bool) -> str:
    input_net = '<net name="DEBUG_INPUT"><node ref="U1" pin="1"/></net>' if assigned else ""
    return (
        '<export><components><comp ref="U1"><value>Synthetic controller</value>'
        '<footprint>Synthetic:IC</footprint><libsource lib="Synthetic" part="Controller"/>'
        '</comp></components><libparts><libpart lib="Synthetic" part="Controller"><pins>'
        '<pin num="1" name="DEBUG_IN" type="input"/>'
        '<pin num="2" name="DEBUG_OUT" type="output"/>'
        "</pins></libpart></libparts><nets>"
        '<net name="DEBUG_OUTPUT"><node ref="U1" pin="2"/></net>'
        f"{input_net}</nets></export>"
    )


def test_open_active_component_pin_has_cli_mcp_parity(tmp_path: Path) -> None:
    asyncio.run(_exercise(tmp_path))


async def _exercise(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic parity case opts into the review prompt",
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

        install_synthetic_netlist(summary, _netlist_xml(assigned=False))
        fault = await compare()
        fault_findings = [item for item in fault.findings if item.rule_id == RULE_ID]
        assert len(fault_findings) == 1
        assert fault_findings[0].evidence["native_symbol_function"] == ("DEBUG_IN",)
        assert fault_findings[0].evidence["native_netlist_sha256"]

        install_synthetic_netlist(summary, _netlist_xml(assigned=True))
        control = await compare()
        assert not any(item.rule_id == RULE_ID for item in control.findings)
