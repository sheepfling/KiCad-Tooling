"""Exact-image native report coverage for exported IPC-D-356 contact identity."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from tests.pcb_export_lint_native_support import (
    CONTACT_RULE,
    PINNED_NATIVE_IMAGE_CASES,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
    refresh_release_artifact_hash,
)
from tests.pcb_export_lint_support import install_synthetic_electrical_receipt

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


@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_d356_contact_coordinate_mismatch_review_cli_mcp(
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
        purpose="Synthetic contact identity source must be committed before export",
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
    d356_path = export_receipt.parent / "fabrication/board.d356"
    board_sha256 = digest(board)
    native_d356_sha256 = digest(d356_path)
    lines = d356_path.read_text(encoding="ascii").splitlines()
    contact_lines = [index for index, line in enumerate(lines) if re.search(r"\bJ1\s+-1\b", line)]
    assert len(contact_lines) == 1
    index = contact_lines[0]
    coordinate = re.search(r"X[+-]\d{6}Y[+-]\d{6}", lines[index])
    assert coordinate is not None
    lines[index] = (
        lines[index][: coordinate.start()] + "X+099999Y+099999" + lines[index][coordinate.end() :]
    )
    d356_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    assert digest(d356_path) != native_d356_sha256
    refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert any(item.rule_id == CONTACT_RULE for item in cli_fault.findings)
    assert cli_fault.topology is not None
    missing_contact = tuple(
        item
        for item in cli_fault.topology.findings
        if item.code == "pcb.export_connectivity.contact_missing_copper"
    )
    assert len(missing_contact) == 1
    assert missing_contact[0].contacts == ("J1.1",)
    d356_binding = next(
        binding for binding in cli_fault.source_bindings if binding.role == "ipc_d356"
    )
    assert d356_binding.path == d356_path.relative_to(root).as_posix()
    assert d356_binding.sha256 == digest(d356_path)
    assert digest(board) == board_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied D356 fault must retain committed board source identity",
        )
        == source
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_d356_contact_net_mismatch_review_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, requirements, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "unaffected-controller-return",
                ("J3.1", "J4.1"),
                basis="Synthetic direct return requirement independent of J1 contact identity",
                net="RETURN_B",
            ),
        ),
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic contact-net source must be committed before export",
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
    d356_path = export_receipt.parent / "fabrication/board.d356"
    board_sha256 = digest(board)
    native_d356_sha256 = digest(d356_path)
    lines = d356_path.read_text(encoding="ascii").splitlines()
    contact_lines = [index for index, line in enumerate(lines) if re.search(r"\bJ1\s+-1\b", line)]
    assert len(contact_lines) == 1
    index = contact_lines[0]
    assert "RETURN_A" in lines[index]
    lines[index] = lines[index].replace("RETURN_A", "RETURN_B", 1)
    d356_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    assert digest(d356_path) != native_d356_sha256
    refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert any(item.rule_id == CONTACT_RULE for item in cli_fault.findings)
    assert not any(item.rule_id == "pcb.export_return_domain" for item in cli_fault.findings)
    assert cli_fault.topology is not None
    mismatches = tuple(
        item
        for item in cli_fault.topology.findings
        if item.code == "pcb.export_connectivity.contact_net_mismatch"
    )
    assert len(mismatches) == 1
    assert mismatches[0].contacts == ("J1.1",)
    assert set(mismatches[0].nets) == {"RETURN_A", "RETURN_B"}
    d356_binding = next(
        binding for binding in cli_fault.source_bindings if binding.role == "ipc_d356"
    )
    assert d356_binding.path == d356_path.relative_to(root).as_posix()
    assert d356_binding.sha256 == digest(d356_path)
    assert digest(board) == board_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied D356 net fault must retain committed board source identity",
        )
        == source
    )
