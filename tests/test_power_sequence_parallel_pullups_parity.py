"""CLI/MCP agreement on a native parallel power-good pull-up."""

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
from tests.test_power_sequence_parallel_pullups import _sequence

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("parallel", (False, True, "other-rail"))
def test_parallel_pullup_cli_mcp_parity(tmp_path, parallel):
    policy = parity_design_lint_policy(DesignLintPolicy(power_sequence_map=_sequence()))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    observed = power_sequence_pullup_netlist()
    if parallel:
        observed = observed.model_copy(
            update={
                "components": {**observed.components, "R2": observed.components["R1"]},
                "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
                "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
                "nets": {
                    **observed.nets,
                    "GOOD_A": (*observed.nets["GOOD_A"], "R2.1"),
                    **(
                        {"OTHER_RAIL": ("R2.2",)}
                        if parallel == "other-rail"
                        else {"VIO": (*observed.nets["VIO"], "R2.2")}
                    ),
                },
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
    assert bool(findings) == bool(parallel)
    if parallel:
        expected = "OTHER_RAIL" if parallel == "other-rail" else "parallel path"
        assert any(expected in issue for issue in findings[0].evidence["issues"])
