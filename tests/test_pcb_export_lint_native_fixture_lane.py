"""Exact-image native export-to-report coverage for LINT-354."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from kicad_tooling import pcb_export_lint
from kicad_tooling.hwrepo.contracts import parse_model_text, read_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport
from tests.pcb_export_lint_native_support import (
    OPEN_RULE as _OPEN_RULE,
)
from tests.pcb_export_lint_native_support import (
    PINNED_NATIVE_IMAGE_CASES,
)
from tests.pcb_export_lint_native_support import (
    PROJECT_ID as _PROJECT_ID,
)
from tests.pcb_export_lint_native_support import (
    RETURN_RULE as _RETURN_RULE,
)
from tests.pcb_export_lint_native_support import (
    capture_native_release_export as _capture_native_release_export,
)
from tests.pcb_export_lint_native_support import (
    direct_return_domain as _direct_return_domain,
)
from tests.pcb_export_lint_native_support import (
    inspect_both_surfaces as _inspect_both_surfaces,
)
from tests.pcb_export_lint_native_support import (
    prepare_native_project as _prepare_native_project,
)
from tests.pcb_export_lint_native_support import (
    replace_copied_release_artifact as _replace_copied_release_artifact,
)
from tests.pcb_export_lint_support import (
    FIXTURE_ROOT,
    install_synthetic_electrical_receipt,
    run_pcb_export_lint_cli,
    run_pcb_export_lint_mcp,
)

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


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_same_net_copper_open_receipt_report_cli_mcp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    version: str,
    image: str,
) -> None:
    root, requirements, settings = _prepare_native_project(
        tmp_path,
        (
            _direct_return_domain(
                "controller-return",
                ("J1.1", "J2.1"),
                basis="Synthetic direct return requirement authored before export",
            ),
        ),
        kicad_version=version,
        image=image,
    )
    assert settings.supplier_formats == ("ipcd356",)

    export_receipt, release_report = _capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    assert (root / "projects/controller/kicad/controller.kicad_prl").is_file()
    post_export_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Native KiCad preferences must not alter committed source identity",
    )
    assert post_export_source.clean
    assert post_export_source == release_report.source
    assert release_report.commands["version"].stdout.strip() == version
    assert release_report.commands["gerbers"].returncode == 0
    assert release_report.commands["drill"].returncode == 0
    assert release_report.commands["ipcd356"].returncode == 0

    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        requirements,
        capture_native=True,
    )
    electrical_report = read_model(electrical_receipt, ElectricalAnalysisReport)
    snapshot_path = root / "build/electrical/pcb-connectivity/snapshot.json"
    snapshot = read_model(snapshot_path, PcbConnectivitySnapshot)
    board = root / "projects/controller/kicad/controller.kicad_pcb"
    d356 = export_receipt.parent / "fabrication/board.d356"
    gerber = export_receipt.parent / "fabrication/controller-B_Cu.gbr"
    assert snapshot.board_sha256 == digest(board)
    assert snapshot.kicad_version == version
    assert snapshot.image == image
    assert all(item.status == "PASS" for item in electrical_report.checks)
    assert electrical_report.commands["pcb-connectivity"].returncode == 0
    assert d356.is_file() and gerber.is_file()

    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-team pcb-export-lint",
            "--root",
            str(root),
            "--project",
            _PROJECT_ID,
            "--export-receipt",
            export_relative,
            "--electrical-receipt",
            electrical_relative,
            "--format",
            "json",
        ],
    )
    pass_code = pcb_export_lint.main()
    cli_pass = parse_model_text(capsys.readouterr().out, PcbGerberX2ReviewReport)
    mcp_pass = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)
    assert cli_pass == mcp_pass
    assert pass_code == 0
    assert cli_pass.status == "PASS", cli_pass.issues

    original_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Native synthetic source must remain committed during export review",
    )
    original_board_sha256 = snapshot.board_sha256
    original_d356_sha256 = digest(d356)
    artifact_path = gerber.relative_to(export_receipt.parent).as_posix()
    _replace_copied_release_artifact(
        export_receipt,
        artifact_path,
        FIXTURE_ROOT / "fault-B_Cu-open.gbr",
    )

    fault_code, cli_fault, mcp_fault = _inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert cli_fault == mcp_fault
    assert fault_code == 1
    assert cli_fault.status == "REVIEW"
    assert any(item.rule_id == _OPEN_RULE for item in cli_fault.findings)
    assert digest(board) == original_board_sha256
    assert digest(d356) == original_d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Native copied-export fault must not mutate the synthetic source",
        )
        == original_source
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_split_return_nets_fail_authored_common_domain(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, requirements, _ = _prepare_native_project(
        tmp_path,
        (
            _direct_return_domain(
                "controller-return",
                ("J1.1", "J3.1"),
                basis="Synthetic requirement that both connector returns share one board domain",
            ),
        ),
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic split-return source must be committed before export",
    )

    export_receipt, release_report = _capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    assert release_report.commands["version"].stdout.strip() == version
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        requirements,
        capture_native=True,
    )
    electrical_report = read_model(electrical_receipt, ElectricalAnalysisReport)
    snapshot = read_model(
        root / "build/electrical/pcb-connectivity/snapshot.json",
        PcbConnectivitySnapshot,
    )
    pad_nets = {item.pad: item.net for item in snapshot.pads}
    assert snapshot.kicad_version == version
    assert snapshot.image == image
    assert pad_nets["J1.1"] == "RETURN_A"
    assert pad_nets["J3.1"] == "RETURN_B"
    assert electrical_report.status == "FAIL"
    assert any(
        item.id == "pcb-return-paths/controller-return/pad/J3.1" and item.status == "FAIL"
        for item in electrical_report.checks
    )

    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    cli_code, cli_report = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp_report = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)
    assert cli_report == mcp_report
    assert cli_code == 1
    assert cli_report.status == "REVIEW"
    assert any(item.rule_id == _RETURN_RULE for item in cli_report.findings)
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Native split-return review must retain its committed source identity",
        )
        == source
    )
