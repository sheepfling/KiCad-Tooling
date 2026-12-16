"""CLI and MCP agree on authored IC return assignments."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE = "power.ic_decoupling_below_project_minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


@pytest.mark.parametrize("return_net,fault", (("GND", False), ("GND_ISO", True)))
def test_return_pin_parity(tmp_path: Path, return_net: str, fault: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(update={"return_pin": "U1.2"})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    root, native = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(ic_decoupling_map=mapping)
    )
    observed = ic_decoupling_netlist(("100nF",), return_net=return_net)
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            findings = [item for item in mcp.findings if item.rule_id == RULE]
            assert len(findings) == int(fault)
            if findings:
                assert "U1.2" in findings[0].message

    asyncio.run(exercise())
