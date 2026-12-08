"""CLI/MCP parity for named-supply track-width map coverage."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride, ValidationSummary
from tests.design_lint_fixtures.pcb_power_pin_track_width import (
    NETLIST_FIXTURE,
    power_track_width_map,
)
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.power_lint,
]

EXPECTED_NETLIST_SHA256 = "e1c4969123837d1ae59b790eb4373071a3a8008311bf2b0664ed7429e476111d"


def _assert_named_rail_scope_review_matches_cli_and_mcp(
    tmp_path: Path, *, rule_id: str, net_name: str
) -> None:
    assert hashlib.sha256(NETLIST_FIXTURE.read_bytes()).hexdigest() == EXPECTED_NETLIST_SHA256
    netlist_source = NETLIST_FIXTURE.read_text(encoding="utf-8")
    assert '<net name="INPUT">' in netlist_source
    netlist_source = netlist_source.replace('<net name="INPUT">', '<net name="+5V">')
    netlist_source = netlist_source.replace('<net name="RETURN">', '<net name="GND">')

    base_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode="review",
                reason="Synthetic project opts into named-rail width-map review.",
            ),
        )
    )
    policies = (
        ("fault", parity_design_lint_policy(base_policy), {net_name}),
        (
            "mapped-control",
            parity_design_lint_policy(
                base_policy.model_copy(
                    update={"pcb_track_width_map": power_track_width_map(net_name)}
                )
            ),
            set(),
        ),
    )

    async def inspect_mcp(root: Path, native: Path) -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for case, policy, expected_nets in policies:
        root, native = synthetic_design_lint_project(tmp_path / case, policy)
        install_source_bound_drc_receipt(root, native)
        netlist_path = native.parent / "netlist.xml"
        netlist_path.write_text(netlist_source, encoding="utf-8")
        summary = read_model(native, ValidationSummary)
        summary = summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "netlist.xml": digest(netlist_path),
                }
            }
        )
        write_model(native, summary)

        process = run_design_lint_cli(tmp_path, root, native)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(inspect_mcp(root, native))
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        findings = tuple(item for item in cli.findings if item.rule_id == rule_id)
        assert {item.evidence["net"][0] for item in findings} == expected_nets


@pytest.mark.design_lint_rule(rule_id="pcb.named_supply_net_track_width_map_coverage")
def test_named_supply_scope_review_matches_cli_and_mcp(tmp_path: Path) -> None:
    _assert_named_rail_scope_review_matches_cli_and_mcp(
        tmp_path,
        rule_id="pcb.named_supply_net_track_width_map_coverage",
        net_name="+5V",
    )


@pytest.mark.design_lint_rule(rule_id="pcb.named_return_net_track_width_map_coverage")
def test_named_return_scope_review_matches_cli_and_mcp(tmp_path: Path) -> None:
    _assert_named_rail_scope_review_matches_cli_and_mcp(
        tmp_path,
        rule_id="pcb.named_return_net_track_width_map_coverage",
        net_name="GND",
    )
