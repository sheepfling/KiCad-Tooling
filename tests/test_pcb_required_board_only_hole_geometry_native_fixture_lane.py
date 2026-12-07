"""Digest-pinned native acceptance for authored board-only NPTH geometry."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_pcb_fixture_support import prepare_pcb_fixture
from kicad_tooling.ci_hosted_pcb_required_board_only_hole_geometry_fixture import (
    pcb_required_board_only_hole_geometry_fixture_lane,
)
from kicad_tooling.hwrepo.electrical import selected_config
from tests.pcb_native_fixture_support import (
    NATIVE_KICAD_PROJECTS,
    copy_reference_checkout,
    lane_event,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.required_board_only_reference"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.parametrize("project,version", NATIVE_KICAD_PROJECTS, ids=lambda value: value)
def test_native_board_only_hole_geometry_fault_and_control_are_source_bound(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    root = copy_reference_checkout(tmp_path / "repository")
    config = selected_config(root, project)
    assert config.kicad_version == version
    log = HostedLog(root, f"native-required-hole-{project}")
    context = prepare_pcb_fixture(
        root,
        project=project,
        image=config.image,
        log=log,
        lane="required board-only NPTH geometry",
        scratch_prefix="required-board-only-hole",
    )

    pcb_required_board_only_hole_geometry_fixture_lane(context, log=log)

    result = lane_event(log, "pcb-required-board-only-hole-geometry-fixture/screen")
    assert result["status"] == "PASS"
    assert result["kicad_version"] == version
    assert result["fault_reference"] == "H1"
    assert result["fault_violations"] == "required_hole_geometry_mismatch"
    assert result["control_reference"] == "H1"
    assert result["control_mismatches"] == ""
    assert result["obround_fault_reference"] == "H1"
    assert result["obround_fault_violations"] == "required_hole_geometry_mismatch"
    assert result["obround_control_reference"] == "H1"
    assert result["obround_control_mismatches"] == ""
    assert result["native_inventory"] == "circular-and-obround-npth-center-drill-and-axis"
    assert result["repeated_evidence"] == "stable"
    for case in ("fault", "control"):
        for key in (f"{case}_board_sha256", f"{case}_snapshot_sha256"):
            value = result[key]
            assert isinstance(value, str) and len(value) == 64
    for case in ("obround_fault", "obround_control"):
        for key in (f"{case}_board_sha256", f"{case}_snapshot_sha256"):
            value = result[key]
            assert isinstance(value, str) and len(value) == 64
