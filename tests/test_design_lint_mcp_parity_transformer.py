"""CLI and MCP preserve transformer finding semantics through one typed service."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.transformer_winding_map_support import (
    custom_transformer_netlist,
    transformer_winding_map,
)

RULE_ID = "component.transformer_winding_same_net"
MAP_MISMATCH_RULE_ID = "component.transformer_winding_map_mismatch"
MAPPED_SHARED_NET_RULE_ID = "component.mapped_transformer_winding_groups_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_transformer_candidate_cli_mcp_parity(tmp_path: Path) -> None:
    rule_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Exercise the synthetic tied-winding review prompt.",
            ),
        )
    )
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(rule_policy),
    )
    observed = NetlistContract(
        components={
            "T1": ComponentContract(
                value="Synthetic transformer",
                footprint="Synthetic:Transformer",
            )
        },
        nets={
            "WINDING_1": ("T1.1", "T1.2"),
            "WINDING_2A": ("T1.3",),
            "WINDING_2B": ("T1.4",),
        },
        component_symbols={"T1": "Transformer:TRANSF1"},
        component_pin_numbers={"T1": ("1", "2", "3", "4")},
    )
    install_synthetic_netlist(native, peer_pin_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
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

    mcp = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    cli_findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    mcp_findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
    assert cli_findings == mcp_findings
    assert len(cli_findings) == 1
    assert cli_findings[0].evidence["pin_assignments"] == (
        "T1.1 -> WINDING_1",
        "T1.2 -> WINDING_1",
    )


@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE_ID)
@pytest.mark.design_lint_rule(rule_id=MAPPED_SHARED_NET_RULE_ID)
def test_mapped_custom_transformer_cli_mcp_fault_and_control_match(tmp_path: Path) -> None:
    for shared_net, case in ((True, "fault"), (False, "control")):
        base = tmp_path / case
        rule_policy = DesignLintPolicy(transformer_winding_map=transformer_winding_map())
        root, native = synthetic_design_lint_project(
            base,
            parity_design_lint_policy(rule_policy),
        )
        observed = custom_transformer_netlist(shared_net=shared_net)
        install_synthetic_netlist(native, peer_pin_netlist_xml(observed))

        process = run_design_lint_cli(base, root, native)
        cli = parse_model_text(process.stdout, DesignLintReport)
        # Other synthetic-project REVIEW findings keep the overall CLI result
        # in review; isolate this rule's control with its finding assertions.
        assert process.returncode == 1, (cli.status, cli.findings)

        async def inspect_mcp(
            project_root: Path = root,
            native_summary: Path = native,
        ) -> DesignLintReport:
            async with Client(create_server(project_root), mode="legacy") as client:
                result = await client.call_tool(
                    "inspect_design_lint",
                    {
                        "project_id": "controller",
                        "native_summary": native_summary.relative_to(project_root).as_posix(),
                    },
                )
                assert not result.is_error, result.content
                assert result.structured_content is not None
                return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

        mcp = asyncio.run(inspect_mcp())
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        cli_findings = tuple(
            item for item in cli.findings if item.rule_id == MAPPED_SHARED_NET_RULE_ID
        )
        mcp_findings = tuple(
            item for item in mcp.findings if item.rule_id == MAPPED_SHARED_NET_RULE_ID
        )
        assert cli_findings == mcp_findings
        assert len(cli_findings) == int(shared_net)
        if shared_net:
            assert (cli.status, mcp.status) == ("REVIEW", "REVIEW")
