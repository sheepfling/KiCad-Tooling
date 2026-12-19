"""CLI and MCP parity for hierarchical label review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text, read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintReport, ProjectManifest, ValidationSummary
from kicad_tooling.validate import hashes
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_RULE_ID = "schematic.sheet_pin_on_wire_interior"


@pytest.mark.design_lint_rule(rule_id=_RULE_ID)
def test_sheet_pin_interior_has_cli_mcp_parity(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=_RULE_ID, mode="review", reason="Synthetic sheet pin interior review"
            ),
        )
    )
    root, native_summary = synthetic_design_lint_project(tmp_path, policy)
    project_dir = root / "projects/controller"
    schematic = project_dir / "kicad/controller.kicad_sch"
    from tempfile import TemporaryDirectory

    from tests.test_schematic_sheet_pin_interior import sheet_pin_interior_fixture

    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        sheet_pin_interior_fixture(directory)
        schematic.write_bytes((directory / "root.kicad_sch").read_bytes())
        (schematic.parent / "channel.kicad_sch").write_bytes(
            (directory / "channel.kicad_sch").read_bytes()
        )
    manifest_path = project_dir / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "required_inputs": (*manifest.required_inputs, "kicad/channel.kicad_sch"),
            }
        ),
    )

    source_hashes = hashes(root, ("projects/controller/kicad",))
    summary = read_model(native_summary, ValidationSummary)
    checks = dict(summary.checks)
    for check_name in ("source_scope", "source_unchanged"):
        checks[check_name] = checks[check_name].model_copy(update={"source_hashes": source_hashes})
    write_model(native_summary, summary.model_copy(update={"checks": checks}))

    cli_process = run_design_lint_cli(tmp_path, root, native_summary)
    assert cli_process.returncode in {0, 1}, cli_process.stderr + cli_process.stdout
    cli = parse_model_text(cli_process.stdout, DesignLintReport)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native_summary.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    findings = {item.rule_id for item in cli.findings}
    assert _RULE_ID in findings
