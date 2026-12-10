"""Exact-image native report coverage for missing plated PCB drill spans."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from tests.pcb_export_lint_native_support import (
    OPEN_RULE,
    PINNED_NATIVE_IMAGE_CASES,
    PLATED_RULE,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
    replace_copied_release_artifact,
)
from tests.pcb_export_lint_support import FIXTURE_ROOT, install_synthetic_electrical_receipt

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_missing_connector_barrel_review_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, requirements, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "controller-return",
                ("J1.1", "J2.1"),
                basis="Synthetic direct return requirement authored before export",
            ),
        ),
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic missing-barrel source must be committed before export",
    )
    export_receipt, release_report = capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    assert release_report.commands["version"].stdout.strip() == version
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        requirements,
        capture_native=True,
    )
    electrical_report = read_model(electrical_receipt, ElectricalAnalysisReport)
    assert electrical_report.status == "PASS"
    assert electrical_report.commands["pcb-connectivity"].returncode == 0
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    control_code, cli_control, mcp_control = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert control_code == 0
    assert cli_control == mcp_control
    assert cli_control.status == "PASS", cli_control.issues

    board = root / "projects/controller/kicad/controller.kicad_pcb"
    d356 = export_receipt.parent / "fabrication/board.d356"
    pth = export_receipt.parent / "fabrication/controller-PTH.drl"
    board_sha256 = digest(board)
    d356_sha256 = digest(d356)
    native_pth_sha256 = digest(pth)
    replace_copied_release_artifact(
        export_receipt,
        "fabrication/controller-PTH.drl",
        FIXTURE_ROOT / "fault-PTH-missing-connector-pad.drl",
    )
    assert digest(pth) != native_pth_sha256

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert any(item.rule_id == PLATED_RULE for item in cli_fault.findings)
    assert any(item.rule_id == OPEN_RULE for item in cli_fault.findings)
    assert cli_fault.topology is not None
    missing_barrel = tuple(
        item
        for item in cli_fault.topology.findings
        if item.code == "pcb.export_connectivity.via_drill_missing"
    )
    assert len(missing_barrel) == 1
    assert missing_barrel[0].contacts == ("J5.1",)
    plated_binding = next(
        binding for binding in cli_fault.source_bindings if binding.role == "plated_drill"
    )
    assert plated_binding.path == pth.relative_to(root).as_posix()
    assert plated_binding.sha256 == digest(pth)
    assert digest(board) == board_sha256
    assert digest(d356) == d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied drill fault must retain committed board source identity",
        )
        == source
    )
