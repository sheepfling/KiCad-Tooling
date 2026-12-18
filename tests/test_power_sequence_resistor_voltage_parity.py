"""CLI/MCP agreement on reviewed pull-up working voltage."""

import asyncio
import json

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.power_sequence_support import RULE_ID, power_sequence_pullup_netlist
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.test_power_sequence_resistor_voltage import _voltage_data

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize(("allowance", "fails"), ((6.6, False), (6.59, True)))
def test_working_voltage_cli_mcp_parity(tmp_path, allowance, fails):
    data = _voltage_data()
    data["stages"][0]["power_good_pullup"]["resistor_voltage_limit"]["allowable_v"] = allowance
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    observed = power_sequence_pullup_netlist().model_copy()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "1k"}),
            }
        }
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect():
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = [item for item in cli.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any("working allowance" in issue for issue in findings[0].evidence["issues"])
