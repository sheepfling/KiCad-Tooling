"""Exact-image native report coverage for exported cross-net copper bridges."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from tests.pcb_export_lint_native_support import (
    PINNED_NATIVE_IMAGE_CASES,
    SHORT_RULE,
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


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_exported_cross_net_bridge_review_cli_mcp(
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
        purpose="Synthetic cross-net export must be committed before review",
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
    board_sha256 = digest(board)
    d356_sha256 = digest(d356)
    replace_copied_release_artifact(
        export_receipt,
        "fabrication/controller-F_Cu.gbr",
        FIXTURE_ROOT / "fault-F_Cu-cross-net-bridge.gbr",
    )

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert any(item.rule_id == SHORT_RULE for item in cli_fault.findings)
    assert cli_fault.topology is not None
    shorts = tuple(
        item for item in cli_fault.topology.findings if item.code == "pcb.export_connectivity.short"
    )
    assert shorts
    assert all(set(item.nets) == {"RETURN_A", "RETURN_B"} for item in shorts)
    assert all(item.layers == ("F.Cu",) for item in shorts)
    assert digest(board) == board_sha256
    assert digest(d356) == d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied cross-net export fault must retain committed source identity",
        )
        == source
    )
