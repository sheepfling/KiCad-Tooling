"""CLI/MCP parity for shared power-good native output types."""

import asyncio
import json

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.power_sequence_support import RULE_ID, power_sequence_pullup_netlist
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.test_power_sequence_shared_outputs import _shared

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("output_type", ("open_collector", "output"))
def test_shared_output_cli_mcp_parity(tmp_path, output_type):
    policy = parity_design_lint_policy(DesignLintPolicy(power_sequence_map=_shared()))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    observed = power_sequence_pullup_netlist()
    observed = observed.model_copy(
        update={
            "nets": {**observed.nets, "GOOD_A": (*observed.nets["GOOD_A"], "U2.3")},
            "pin_electrical_types": {"U1.3": output_type, "U2.3": output_type},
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
    assert bool(findings) == (output_type != "open_collector")
