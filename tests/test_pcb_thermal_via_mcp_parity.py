"""CLI/MCP parity for source-bound project-authored thermal-via coverage."""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling import design_lint as design_lint_cli
from kicad_tooling.hwrepo import design_lint_project_inspection
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan_defaults import (
    unconfigured_pcb_geometry_reports,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.mcp_parity_support import semantic_design_lint_report
from tests.pcb_thermal_via_support import (
    snapshot,
    source_evidence,
    thermal_map,
)
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.parity_lint]


def _install_thermal_netlist(summary_path: Path) -> None:
    install_synthetic_netlist(
        summary_path,
        '<export><components><comp ref="U1"><value>Synthetic IC</value>'
        "<footprint>Synthetic:ThermalPad</footprint><fields></fields>"
        '<libsource lib="Device" part="U"/><units><unit name="A"><pins>'
        '<pin num="1"/></pins></unit></units></comp></components><libparts>'
        '<libpart lib="Device" part="U"><pins><pin num="1" name="PGND" '
        'type="passive"/></pins></libpart></libparts><nets><net name="PGND">'
        '<node ref="U1" pin="1"/></net></nets></export>',
    )


@pytest.mark.parametrize(
    ("connected_vias", "mode", "expected_coverage", "expected_findings", "expected_status"),
    (
        (1, "review", "INCOMPLETE", 1, "REVIEW"),
        (1, "block", "INCOMPLETE", 1, "FAIL"),
        # The synthetic project's unrelated baseline obligations still leave
        # the aggregate report in REVIEW in these clean/off thermal cases.
        (2, "review", "COMPLETE", 0, "REVIEW"),
        (1, "off", "DISABLED", 0, "REVIEW"),
    ),
    ids=("review-fault", "blocking-fault", "valid-control", "explicit-off"),
)
def test_thermal_via_fault_control_and_policy_match_cli_and_mcp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    connected_vias: int,
    mode: str,
    expected_coverage: str,
    expected_findings: int,
    expected_status: str,
) -> None:
    authored = thermal_map()
    rules = (
        ()
        if mode == "review"
        else (
            DesignLintRuleOverride(
                rule_id="pcb.thermal_via_coverage",
                mode=mode,
                reason="Synthetic CLI/MCP policy parity fixture",
            ),
        )
    )
    policy = DesignLintPolicy(pcb_thermal_via_map=authored, rules=rules)
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_thermal_netlist(native)

    def scan(root: Path, config, coach, active_policy, native_summary: Path):
        del native_summary
        observed = snapshot(
            connected_offsets_nm=tuple(
                (100_000 * (index + 1), 0) for index in range(connected_vias)
            ),
        ).model_copy(
            update={
                "board_sha256": digest(root / Path(config.project).with_suffix(".kicad_pcb")),
                "kicad_version": config.kicad_version,
                "image": config.image,
            }
        )
        evidence = replace(
            source_evidence(observed),
            board_path=Path(config.project).with_suffix(".kicad_pcb").as_posix(),
            snapshot_relative_path="build/design-lint/synthetic-thermal-via/snapshot.json",
        )
        override = next(
            (item for item in active_policy.rules if item.rule_id == "pcb.thermal_via_coverage"),
            None,
        )
        report = pcb_thermal_via_coverage(
            authored,
            evidence=evidence,
            netlist_sha256=coach.netlist_sha256,
            netlist=coach.observed,
            mode="review" if override is None else override.mode,
        )
        defaults = unconfigured_pcb_geometry_reports(
            project_kind=ProjectKind.PCB,
            inventory_mode="off",
        )
        return replace(defaults, thermal_via=report)

    monkeypatch.setattr(design_lint_project_inspection, "scan_pcb_geometry", scan)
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
    design_lint_cli.main()
    cli_report = DesignLintReport.model_validate_json(capsys.readouterr().out)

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

    mcp_payload = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_payload)
    assert cli_report.pcb_thermal_via_coverage.status == expected_coverage
    assert mcp_payload.pcb_thermal_via_coverage.status == expected_coverage
    assert mcp_payload.status == expected_status
    assert (
        len([item for item in mcp_payload.findings if item.rule_id == "pcb.thermal_via_coverage"])
        == expected_findings
    )

    if expected_findings:
        payload = mcp_payload.model_dump()
        payload["findings"] = tuple(
            item for item in payload["findings"] if item["rule_id"] != "pcb.thermal_via_coverage"
        )
        with pytest.raises(ValueError, match="Thermal-via findings"):
            DesignLintReport.model_validate(payload)

    if expected_findings:
        payload = mcp_payload.model_dump()
        altered = []
        for item in payload["findings"]:
            if item["rule_id"] == "pcb.thermal_via_coverage":
                item = {**item, "evidence": {**item["evidence"], "pad": ("U9.9",)}}
            altered.append(item)
        with pytest.raises(ValueError, match="Thermal-via findings"):
            DesignLintReport.model_validate({**payload, "findings": tuple(altered)})
