"""CLI/MCP parity for project-authored PCB thermal-pad via coverage."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling import design_lint as design_lint_cli
from kicad_tooling.hwrepo import design_lint_project_inspection
from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import map_sha256
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan_result import (
    PcbGeometryCoverageReports,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
)
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCoverageReport
from kicad_tooling.hwrepo.pcb_drc_models import PcbSignalPathRuleCoverageReport
from kicad_tooling.hwrepo.pcb_keepout_models import PcbKeepoutCoverageReport
from kicad_tooling.hwrepo.pcb_protection_path_models import PcbProtectionPathCoverageReport
from kicad_tooling.hwrepo.pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from kicad_tooling.hwrepo.pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from kicad_tooling.hwrepo.pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaCoverageReport,
    thermal_via_pad_copper_request_set,
)
from kicad_tooling.hwrepo.pcb_thermal_vias import pcb_thermal_via_entries
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import (
    PcbTouchPadClearanceCoverageReport,
)
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from tests.mcp_parity_support import semantic_design_lint_report
from tests.pcb_thermal_vias_support import mapping, requirement, snapshot
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.parity_lint]


def _coverage(
    root,
    config,
    coach,
    authored,
    *,
    connected_count: int,
    diameter_nm: int = 600_000,
    drill_nm: int = 300_000,
    pad_copper_inside_count: int = 0,
    pad_copper_full_inside_count: int = 0,
    pad_copper_edge_clearances_nm: tuple[int | None, ...] | None = None,
) -> PcbThermalViaCoverageReport:
    board_relative = Path(config.project).with_suffix(".kicad_pcb").as_posix()
    board_sha256 = digest(root / board_relative)
    span = authored.requirements[0].required_layer_spans[0]
    vias = tuple(
        (index * 20_000, 0, span.start_layer, span.end_layer, True)
        for index in range(1, connected_count + 1)
    )
    requests = thermal_via_pad_copper_request_set(authored)
    native = snapshot(
        vias,
        diameter_nm=diameter_nm,
        drill_nm=drill_nm,
        pad_copper_requests=requests,
        center_inside_by_via=tuple(
            index < pad_copper_inside_count for index in range(connected_count)
        ),
        copper_contained_by_via=tuple(
            index < pad_copper_full_inside_count for index in range(connected_count)
        ),
        copper_edge_clearances_by_via=pad_copper_edge_clearances_nm,
    ).model_copy(
        update={
            "board_sha256": board_sha256,
            "kicad_version": config.kicad_version,
            "image": config.image,
        }
    )
    entries = pcb_thermal_via_entries(authored, native)
    status = "COMPLETE" if all(item.status == "COMPLETE" for item in entries) else "INCOMPLETE"
    snapshot_sha256 = hashlib.sha256(native.model_dump_json().encode("utf-8")).hexdigest()
    return PcbThermalViaCoverageReport(
        status=status,
        mode="review",
        map_sha256=map_sha256(authored),
        board_path=board_relative,
        board_sha256=board_sha256,
        snapshot_path="build/design-lint/synthetic-thermal-via-snapshot.json",
        snapshot_sha256=snapshot_sha256,
        probe_sha256=native.probe_sha256,
        kicad_version=native.kicad_version,
        image=native.image,
        netlist_sha256=coach.netlist_sha256,
        entries=entries,
    )


def _disable_unrelated_inventory(policy: DesignLintPolicy) -> DesignLintPolicy:
    overrides = {item.rule_id: item for item in policy.rules}
    for rule_id in (
        "pcb.schematic_component_inventory",
        "pcb.schematic_pcb_dnp_mismatch",
        "pcb.schematic_pcb_value_mismatch",
    ):
        overrides[rule_id] = DesignLintRuleOverride(
            rule_id=rule_id,
            mode="off",
            reason="Synthetic parity fixture isolates thermal-via coverage",
        )
    return policy.model_copy(update={"rules": tuple(overrides.values())})


def _install_geometry_scan(
    monkeypatch,
    *,
    connected_count: int,
    diameter_nm: int = 600_000,
    drill_nm: int = 300_000,
    pad_copper_inside_count: int = 0,
    pad_copper_full_inside_count: int = 0,
    pad_copper_edge_clearances_nm: tuple[int | None, ...] | None = None,
) -> None:
    def scan(
        root,
        config,
        coach,
        policy,
        native_summary,
        *,
        policy_indexes=None,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ):
        assert project_configuration_sources is not None
        assert project_configuration_sources.config == config
        authored = policy.pcb_thermal_via_map
        assert authored is not None
        thermal = _coverage(
            root,
            config,
            coach,
            authored,
            connected_count=connected_count,
            diameter_nm=diameter_nm,
            drill_nm=drill_nm,
            pad_copper_inside_count=pad_copper_inside_count,
            pad_copper_full_inside_count=pad_copper_full_inside_count,
            pad_copper_edge_clearances_nm=pad_copper_edge_clearances_nm,
        )
        return PcbGeometryCoverageReports(
            decoupling=PcbDecouplingCoverageReport(),
            protection_path=PcbProtectionPathCoverageReport(),
            track_width=PcbTrackWidthCoverageReport(),
            reference_plane=PcbReferencePlaneCoverageReport(),
            switching_loop=PcbSwitchingLoopCoverageReport(),
            signal_path=PcbSignalPathRuleCoverageReport(),
            keepout=PcbKeepoutCoverageReport(),
            rf_antenna=PcbRfModuleAntennaCoverageReport(),
            touch_pad_clearance=PcbTouchPadClearanceCoverageReport(),
            component_inventory=PcbComponentInventoryCoverageReport(),
            thermal_via=thermal,
        )

    monkeypatch.setattr(design_lint_project_inspection, "scan_pcb_geometry", scan)


def _read_mcp_report(root: Path, native: Path) -> DesignLintReport:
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

    return asyncio.run(inspect_mcp())


def test_disabled_thermal_via_coverage_matches_cli_and_mcp(tmp_path: Path) -> None:
    authored = mapping()
    policy = _disable_unrelated_inventory(
        DesignLintPolicy(
            pcb_thermal_via_map=authored,
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.thermal_via_coverage",
                    mode="off",
                    reason="Synthetic parity fixture disables via review",
                ),
            ),
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli_report = parse_model_text(process.stdout, DesignLintReport)

    mcp_report = _read_mcp_report(root, native)

    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    assert mcp_report.pcb_thermal_via_coverage.status == "DISABLED"
    assert mcp_report.pcb_thermal_via_coverage.map_sha256 == map_sha256(authored)


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
@pytest.mark.parametrize(
    (
        "minimum",
        "minimum_diameter_um",
        "minimum_drill_um",
        "minimum_vias_inside_pad_copper",
        "minimum_vias_fully_contained_in_pad_copper",
        "diameter_nm",
        "drill_nm",
        "pad_copper_inside_count",
        "pad_copper_full_inside_count",
        "expected_status",
    ),
    (
        (3, None, None, None, None, 600_000, 300_000, 0, 0, "INCOMPLETE"),
        (2, None, None, None, None, 600_000, 300_000, 0, 0, "COMPLETE"),
        (2, 601, 301, None, None, 600_000, 300_000, 0, 0, "INCOMPLETE"),
        (2, 600, 300, None, None, 600_000, 300_000, 0, 0, "COMPLETE"),
        (2, None, None, 2, None, 600_000, 300_000, 1, 0, "INCOMPLETE"),
        (2, None, None, 2, None, 600_000, 300_000, 2, 0, "COMPLETE"),
        (2, None, None, None, 2, 600_000, 300_000, 2, 1, "INCOMPLETE"),
        (2, None, None, None, 2, 600_000, 300_000, 2, 2, "COMPLETE"),
    ),
    ids=(
        "missing-via-fault",
        "exact-count-control",
        "undersized-via-fault",
        "size-boundary-control",
        "pad-copper-fault",
        "pad-copper-control",
        "full-copper-containment-fault",
        "full-copper-containment-control",
    ),
)
def test_enabled_thermal_via_fault_and_control_match_cli_and_mcp(
    tmp_path: Path,
    monkeypatch,
    capsys,
    minimum: int,
    minimum_diameter_um: int | None,
    minimum_drill_um: int | None,
    minimum_vias_inside_pad_copper: int | None,
    minimum_vias_fully_contained_in_pad_copper: int | None,
    diameter_nm: int,
    drill_nm: int,
    pad_copper_inside_count: int,
    pad_copper_full_inside_count: int,
    expected_status: str,
) -> None:
    authored = mapping(
        requirement(
            minimum=minimum,
            minimum_diameter_um=minimum_diameter_um,
            minimum_drill_um=minimum_drill_um,
            minimum_vias_inside_pad_copper=minimum_vias_inside_pad_copper,
            minimum_vias_fully_contained_in_pad_copper=(minimum_vias_fully_contained_in_pad_copper),
        )
    )
    policy = _disable_unrelated_inventory(DesignLintPolicy(pcb_thermal_via_map=authored))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_geometry_scan(
        monkeypatch,
        connected_count=2,
        diameter_nm=diameter_nm,
        drill_nm=drill_nm,
        pad_copper_inside_count=pad_copper_inside_count,
        pad_copper_full_inside_count=pad_copper_full_inside_count,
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
    exit_code = design_lint_cli.main()
    cli_report = parse_model_text(capsys.readouterr().out, DesignLintReport)

    mcp_report = _read_mcp_report(root, native)

    # The synthetic native summary is deliberately FAIL, so its overall CLI
    # exit remains 1 even when this rule's complete control emits no finding.
    assert exit_code in {0, 1}
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    assert mcp_report.pcb_thermal_via_coverage.status == expected_status
    findings = tuple(
        item for item in mcp_report.findings if item.rule_id == "pcb.thermal_via_coverage"
    )
    assert len(findings) == (1 if expected_status == "INCOMPLETE" else 0)


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
@pytest.mark.parametrize(
    ("clearances_nm", "expected_status"),
    (
        ((699_999, 700_000), "INCOMPLETE"),
        ((700_000, 700_000), "COMPLETE"),
    ),
    ids=("edge-margin-fault", "inclusive-edge-margin-control"),
)
def test_via_copper_edge_margin_matches_cli_and_mcp(
    tmp_path: Path,
    monkeypatch,
    capsys,
    clearances_nm: tuple[int, ...],
    expected_status: str,
) -> None:
    authored = mapping(
        requirement(
            minimum=2,
            minimum_vias_fully_contained_in_pad_copper=2,
            minimum_via_copper_edge_margin_um=700,
        )
    )
    policy = _disable_unrelated_inventory(DesignLintPolicy(pcb_thermal_via_map=authored))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    _install_geometry_scan(
        monkeypatch,
        connected_count=2,
        pad_copper_inside_count=2,
        pad_copper_full_inside_count=2,
        pad_copper_edge_clearances_nm=clearances_nm,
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
    exit_code = design_lint_cli.main()
    cli_report = parse_model_text(capsys.readouterr().out, DesignLintReport)
    mcp_report = _read_mcp_report(root, native)

    assert exit_code in {0, 1}
    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    (entry,) = mcp_report.pcb_thermal_via_coverage.entries
    assert entry.status == expected_status
    assert sorted(item.via_copper_edge_clearance_nm for item in entry.measurements) == list(
        clearances_nm
    )
