"""Exact-image regression for native via joins without D356 via records."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from tests.pcb_export_lint_native_support import (
    OPEN_RULE,
    PINNED_NATIVE_IMAGE_CASES,
    RETURN_RULE,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
    refresh_release_artifact_hash,
    replace_copied_release_artifact,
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

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology-4layer"
FOUR_LAYER_STACK = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
D356_ARTIFACT = "fabrication/board.d356"
INNER_COPPER_ARTIFACT = "fabrication/controller-In1_Cu.gbr"


def _remove_d356_plated_contact_records(path: Path) -> tuple[int, int]:
    lines = path.read_text(encoding="ascii").splitlines(keepends=True)
    via_records = tuple(
        line for line in lines if line.startswith(("307", "317")) and line[20:26].strip() == "VIA"
    )
    omitted_pads = {"J5", "J6"}
    pad_records = tuple(
        line
        for line in lines
        if line.startswith(("317", "327"))
        and len(line.split()) > 1
        and line.split()[1] in omitted_pads
    )
    if not via_records:
        raise AssertionError("Native D356 export did not contain a via contact to omit")
    if len(pad_records) != len(omitted_pads):
        raise AssertionError("Native D356 export did not contain both plated pad contacts to omit")
    removed = (*via_records, *pad_records)
    path.write_text("".join(line for line in lines if line not in removed), encoding="ascii")
    return len(via_records), len(pad_records)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_plated_paths_survive_missing_d356_records_and_detect_open_export(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, requirements, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "native-via-return",
                ("J1.1", "J2.1"),
                basis="Synthetic direct return requirement authored before native export",
            ),
        ),
        pcb_source=(FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes(),
        gerber_layers=FOUR_LAYER_STACK,
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic contact omission lane must start from committed board source",
    )
    assert source.clean and source.commit is not None
    export_receipt, release_report = capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    assert release_report.commands["version"].stdout.strip() == version
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        requirements,
        capture_native=True,
    )
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    d356 = export_receipt.parent / D356_ARTIFACT
    board = root / "projects/controller/kicad/controller.kicad_pcb"
    board_sha256 = digest(board)
    omitted_vias, omitted_pads = _remove_d356_plated_contact_records(d356)
    refresh_release_artifact_hash(export_receipt, D356_ARTIFACT)

    control_code, cli_control, mcp_control = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert omitted_vias >= 2
    assert omitted_pads == 2
    assert control_code == 0
    assert cli_control == mcp_control
    assert cli_control.status == "PASS", cli_control.issues
    assert cli_control.topology is not None
    assert not {
        "pcb.export_connectivity.open",
        "pcb.export_connectivity.uncontacted_copper",
    } & {finding.code for finding in cli_control.topology.findings}
    assert digest(d356) in cli_control.topology.source_sha256s

    replace_copied_release_artifact(
        export_receipt,
        INNER_COPPER_ARTIFACT,
        FIXTURE_ROOT / "fault-In1_Cu-open.gbr",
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
    assert {OPEN_RULE, RETURN_RULE} <= {item.rule_id for item in cli_fault.findings}
    assert cli_fault.topology is not None
    assert any(
        finding.code == "pcb.export_connectivity.open" for finding in cli_fault.topology.findings
    )
    assert digest(board) == board_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied fabrication faults must retain committed board source identity",
        )
        == source
    )
