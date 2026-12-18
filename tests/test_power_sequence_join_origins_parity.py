"""Common-event root offsets survive CLI and MCP policy parsing."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.power_sequence_join_support import independent_roots_data, join_netlist
from tests.power_sequence_support import RULE_ID
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize(("latest", "fails"), ((2.3, False), (2.29, True)))
def test_independent_root_offsets_parity(tmp_path: Path, latest: float, fails: bool) -> None:
    data = independent_roots_data()
    data["join_deadlines"][0]["latest_enable_ms"] = latest
    observed = join_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U5": observed.components["U1"].model_copy(update={"part_id": "SYNTH-REG-E"}),
            },
            "component_symbols": {
                **observed.component_symbols,
                "U5": observed.component_symbols["U1"],
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "U5": ("1", "2", "3")},
            "nets": {
                **observed.nets,
                "GOOD_A": tuple(p for p in observed.nets["GOOD_A"] if p != "U4.1"),
                "GOOD_E": ("U5.3", "U4.1"),
                "CONTROL_E": ("U5.1",),
                "RAIL_E": ("U5.2",),
            },
        }
    )
    policy = parity_design_lint_policy(
        DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data))
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(asyncio.run(inspect()))
    findings = [item for item in cli.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any("all-of enable" in issue for issue in findings[0].evidence["issues"])
