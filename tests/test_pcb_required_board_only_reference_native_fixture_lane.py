"""Digest-pinned KiCad acceptance for required board-only references."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_pcb_fixture_support import prepare_pcb_fixture
from kicad_tooling.ci_hosted_pcb_required_board_only_reference_fixture import (
    pcb_required_board_only_reference_fixture_lane,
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
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

RULE_ID = "pcb.required_board_only_reference"


@pytest.mark.parametrize("project,version", NATIVE_KICAD_PROJECTS, ids=lambda value: value)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_required_board_only_reference_fault_and_control_are_source_bound(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    root = copy_reference_checkout(tmp_path / "repository")
    config = selected_config(root, project)
    assert config.kicad_version == version
    log = HostedLog(root, f"native-required-board-only-{project}")
    context = prepare_pcb_fixture(
        root,
        project=project,
        image=config.image,
        log=log,
        lane="required board-only reference",
        scratch_prefix="required-board-only-reference",
    )

    pcb_required_board_only_reference_fixture_lane(context, log=log)

    result = lane_event(log, "pcb-required-board-only-reference-fixture/screen")
    assert result["status"] == "PASS"
    assert result["kicad_version"] == version
    assert result["fault_reference"] == "J2"
    assert result["fault_violations"] == "board_reference_missing"
    assert result["control_reference"] == "J2"
    assert result["control_mismatches"] == ""
    assert result["native_netlist_and_board_evidence"] == "true"
    assert result["repeated_evidence"] == "stable"
    for case in ("fault", "control"):
        board_sha256 = result[f"{case}_board_sha256"]
        snapshot_sha256 = result[f"{case}_snapshot_sha256"]
        assert isinstance(board_sha256, str) and len(board_sha256) == 64
        assert isinstance(snapshot_sha256, str) and len(snapshot_sha256) == 64
