"""CLI and MCP parity for cross interface equal voltage inputs review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintReport
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

_RULE_ID = "connector.cross_interface_equal_voltage_inputs"


@pytest.mark.design_lint_rule(rule_id=_RULE_ID)
def test_cross_interface_equal_voltage_inputs_has_cli_mcp_parity(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=_RULE_ID,
                mode="review",
                reason="Synthetic cross interface equal voltage inputs review",
            ),
        )
    )
    root, native_summary = synthetic_design_lint_project(tmp_path, policy)
    from tests.synthetic_design_lint_project import install_synthetic_netlist

    netlist = (
        '<export><components><comp ref="J1"><value>USB</value><footprint>Test:USB</footprint>'
        '<libsource lib="Test" part="USB"/></comp><comp ref="J2"><value>Serial</value>'
        '<footprint>Test:Serial</footprint><libsource lib="Test" part="Serial"/></comp>'
        '</components><libparts><libpart lib="Test" part="USB"><pins>'
        '<pin num="1" name="VBUS" type="power_in"/></pins></libpart>'
        '<libpart lib="Test" part="Serial"><pins><pin num="1" name="VCC" type="power_in"/>'
        '</pins></libpart></libparts><nets><net name="+3V3"><node ref="J1" pin="1"/>'
        '</net><net name="3.3V"><node ref="J2" pin="1"/></net></nets></export>'
    )
    install_synthetic_netlist(native_summary, netlist)
    cli_process = run_design_lint_cli(tmp_path, root, native_summary)
    assert cli_process.returncode in {0, 1}, cli_process.stderr + cli_process.stdout
    cli = parse_model_text(cli_process.stdout, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native_summary.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = {item.rule_id for item in cli.findings}
    assert _RULE_ID in findings
