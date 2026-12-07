"""CLI and MCP parity for configured via-pad overlap REVIEW findings."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling import design_lint as design_lint_cli
from kicad_tooling.hwrepo import design_lint_project_inspection
from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    PcbKeepoutCoverageReport,
    PcbProtectionPathCoverageReport,
    PcbReferencePlaneCoverageReport,
    PcbRfModuleAntennaCoverageReport,
    PcbSignalPathRuleCoverageReport,
    PcbSwitchingLoopCoverageReport,
)
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
)
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCoverageReport
from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaCoverageReport
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import (
    PcbTouchPadClearanceCoverageReport,
)
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from kicad_tooling.hwrepo.pcb_via_pad import RULE_ID
from tests.mcp_parity_support import semantic_design_lint_report
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_via_pad_overlap_review_matches_cli_and_mcp(tmp_path: Path, monkeypatch, capsys) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Exercise opt-in synthetic via-pad review through both public surfaces",
            ),
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_source_bound_drc_receipt(root, native)
    candidate = Candidate(
        rule_id=RULE_ID,
        subject="J1.1 via abcdef012345 on F.Cu",
        message=(
            "The native via drill overlaps fitted SMD pad copper; review via filling, capping, "
            "tenting, and assembly intent. The overlap alone does not establish a fabrication defect."
        ),
        evidence={
            "pad": ("J1.1",),
            "via_id": ("abcdef012345" + "a" * 52,),
            "layer": ("F.Cu",),
            "board_sha256": ("b" * 64,),
            "snapshot_sha256": ("c" * 64,),
            "probe_sha256": ("d" * 64,),
        },
    )

    def synthetic_geometry_scan(*_args, **_kwargs):
        return (
            PcbDecouplingCoverageReport(),
            PcbProtectionPathCoverageReport(),
            PcbTrackWidthCoverageReport(),
            PcbReferencePlaneCoverageReport(),
            PcbSwitchingLoopCoverageReport(),
            PcbSignalPathRuleCoverageReport(),
            PcbKeepoutCoverageReport(),
            PcbRfModuleAntennaCoverageReport(),
            PcbTouchPadClearanceCoverageReport(),
            PcbComponentInventoryCoverageReport(),
            PcbThermalViaCoverageReport(),
            (candidate,),
        )

    monkeypatch.setattr(
        design_lint_project_inspection, "scan_pcb_geometry", synthetic_geometry_scan
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-team-design-lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            native.relative_to(root).as_posix(),
            "--format",
            "json",
        ],
    )
    assert design_lint_cli.main() == 1
    cli_report = parse_model_text(capsys.readouterr().out, DesignLintReport)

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

    mcp_report = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    findings = tuple(item for item in mcp_report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    (finding,) = findings
    assert finding.mode == "review" and finding.disposition == "OPEN"
    assert finding.subject == candidate.subject
    assert finding.evidence["layer"] == ("F.Cu",)
