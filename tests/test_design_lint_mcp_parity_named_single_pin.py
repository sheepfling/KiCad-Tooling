"""CLI and MCP expose the same named singleton review."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text, read_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ValidationSummary,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


def test_named_single_pin_cli_mcp_parity(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="schematic.named_single_pin_net",
                    mode="review",
                    reason="Synthetic review",
                ),
            )
        ),
    )
    netlist = native.parent / "netlist.xml"
    summary = read_model(native, ValidationSummary)
    netlist.write_text(
        '<export><components><comp ref="U1"><value>Synthetic</value>'
        '<footprint>Synthetic:Part</footprint><libsource lib="Synthetic" part="Part"/>'
        '</comp></components><libparts><libpart lib="Synthetic" part="Part"><pins>'
        '<pin num="1" name="A" type="passive"/><pin num="2" name="B" type="passive"/>'
        '</pins></libpart></libparts><nets><net name="DATA"><node ref="U1" pin="1"/></net>'
        '<net name="OTHER"><node ref="U1" pin="2"/></net></nets></export>',
        encoding="utf-8",
    )
    from kicad_tooling.hwrepo.contracts import write_model

    write_model(
        native,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)}
            }
        ),
    )

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = parse_model_text(process.stdout, DesignLintReport)
    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert "schematic.named_single_pin_net" in {item.rule_id for item in cli.findings}
