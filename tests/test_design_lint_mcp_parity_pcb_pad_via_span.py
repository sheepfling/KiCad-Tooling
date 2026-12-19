"""Exercise placed microvia review through the shared CLI and MCP routes."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_pad_via_span import (
    PcbPadViaSpan,
    PcbPadViaSpanMap,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot
from tests.source_bound_pcb_parity_support import run_design_lint_cli_in_process
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.pad_via_span_incomplete"),
]


def test_pad_via_span_matches_cli_and_mcp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from kicad_tooling.hwrepo.evidence import digest
    from tests.source_bound_pcb_parity_support import install_synthetic_native_pcb_capture

    policy = DesignLintPolicy(
        pcb_pad_via_span_map=PcbPadViaSpanMap(
            basis="Synthetic process",
            requirements=(
                PcbPadViaSpan(
                    pad="J1.1",
                    footprint="Synthetic:Pad",
                    id="transition",
                    basis="Synthetic transition",
                    net="RETURN",
                    kind="micro",
                    start_layer="F.Cu",
                    end_layer="In1.Cu",
                    minimum_count=1,
                ),
            ),
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)

    board = root / "projects/controller/kicad/controller.kicad_pcb"
    install_synthetic_native_pcb_capture(monkeypatch, {digest(board): _snapshot(())})
    code, output = run_design_lint_cli_in_process(
        root, native, baseline_report=None, monkeypatch=monkeypatch, capsys=capsys
    )
    assert code == 1
    cli_report = DesignLintReport.model_validate_json(output)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp)
    assert any(item.rule_id == "pcb.pad_via_span_incomplete" for item in mcp.findings)
