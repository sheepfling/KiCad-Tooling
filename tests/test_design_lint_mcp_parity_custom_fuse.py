"""CLI/MCP parity for an exact-role-mapped custom fuse review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.component_role_models import (
    ComponentRoleBinding,
    ComponentRoleMap,
    ComponentRolePin,
)
from kicad_tooling.hwrepo.contracts import parse_model_text, read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ValidationSummary,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
]


@pytest.mark.design_lint_rule(rule_id="component.two_pin_fuse_same_net")
def test_mapped_custom_fuse_same_net_lint_cli_mcp_parity(tmp_path: Path) -> None:
    """Both surfaces honor one exact project role map and its distinct-net control."""
    role_map = ComponentRoleMap(
        entries=(
            ComponentRoleBinding(
                part_id="training-fuse",
                symbol="Training:Fuse_2pin",
                footprint="Training:Fuse_1206",
                role="fuse",
                pins=(
                    ComponentRolePin(number="1", function="P1", electrical_type="passive"),
                    ComponentRolePin(number="2", function="P2", electrical_type="passive"),
                ),
                basis="Synthetic parity fixture reviews this exact custom fuse identity",
            ),
        )
    )
    root, native = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(component_role_map=role_map)
    )
    netlist = native.parent / "netlist.xml"

    def write_netlist(same_net: bool) -> None:
        nets = (
            '<net name="BYPASSED"><node ref="F1" pin="1"/><node ref="F1" pin="2"/></net>'
            if same_net
            else '<net name="INPUT"><node ref="F1" pin="1"/></net>'
            '<net name="OUTPUT"><node ref="F1" pin="2"/></net>'
        )
        netlist.write_text(
            "<export><components>"
            '<comp ref="F1"><value>1A</value>'
            "<footprint>Training:Fuse_1206</footprint>"
            '<fields><field name="PART_ID">training-fuse</field></fields>'
            '<libsource lib="Training" part="Fuse_2pin"/></comp>'
            "</components><libparts>"
            '<libpart lib="Training" part="Fuse_2pin"><pins>'
            '<pin num="1" name="P1" type="passive"/>'
            '<pin num="2" name="P2" type="passive"/>'
            f"</pins></libpart></libparts><nets>{nets}</nets></export>",
            encoding="utf-8",
        )
        summary = read_model(native, ValidationSummary)
        write_model(
            native,
            summary.model_copy(
                update={
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist),
                    }
                }
            ),
        )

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

    def compare() -> DesignLintReport:
        process = run_design_lint_cli(tmp_path, root, native)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli_report = parse_model_text(process.stdout, DesignLintReport)
        mcp_report = asyncio.run(inspect_mcp())
        assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
        return cli_report

    write_netlist(same_net=True)
    fault = compare()
    finding = next(
        item for item in fault.findings if item.rule_id == "component.two_pin_fuse_same_net"
    )
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["classified_role"] == ("fuse",)
    assert finding.evidence["role_part_id"] == ("training-fuse",)

    write_netlist(same_net=False)
    control = compare()
    assert "component.two_pin_fuse_same_net" not in {item.rule_id for item in control.findings}
