"""Verify CLI/MCP parity for compound supply role conflicts."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.pin_function_net_role_conflict"),
]


@pytest.mark.parametrize(
    ("net", "rule"),
    (
        ("GND", "power.pin_function_net_role_conflict"),
        ("-5V", "power.named_supply_pin_on_negative_rail"),
    ),
)
def test_compound_supply_role_cli_mcp_parity(tmp_path: Path, net: str, rule: str) -> None:
    root, native = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    xml = (
        '<export><components><comp ref="J1"><value>Port</value><footprint>Test:Port</footprint>'
        '<libsource lib="Test" part="Port"/></comp></components>'
        '<libparts><libpart lib="Test" part="Port"><pins>'
        '<pin num="1" name="USB_VBUS" type="passive"/><pin num="2" name="GND" type="passive"/>'
        f'</pins></libpart></libparts><nets><net name="{net}"><node ref="J1" pin="1"/>'
        '<node ref="J1" pin="2"/></net></nets></export>'
    )
    install_synthetic_netlist(native, xml)
    result = run_design_lint_cli(tmp_path, root, native)
    assert result.returncode in {0, 1}, result.stderr + result.stdout
    cli = parse_model_text(result.stdout, DesignLintReport)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            response = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not response.is_error, response.content
            assert response.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(response.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(asyncio.run(inspect()))
    assert any(item.rule_id == rule for item in cli.findings)
