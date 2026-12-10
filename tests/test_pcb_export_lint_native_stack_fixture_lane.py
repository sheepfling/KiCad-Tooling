"""Exact-image native report coverage for a four-layer exported return path."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from tests.pcb_export_lint_native_support import (
    OPEN_RULE,
    PINNED_NATIVE_IMAGE_CASES,
    RETURN_RULE,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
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


def _partial_span_board(endpoint_via_kind: str) -> str:
    """Build a synthetic outer-to-inner-to-outer plated route."""
    board = (FIXTURE_ROOT / "synthetic.kicad_pcb").read_text(encoding="utf-8")
    for x, kind, layers in (
        (12, endpoint_via_kind, ("F.Cu", "In1.Cu")),
        (18, "blind", ("F.Cu", "In2.Cu")),
    ):
        old = f'(via (at {x} 10) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net 1)'
        new = (
            f"(via {kind} (at {x} 10) (size 0.6) (drill 0.3) "
            f'(layers "{layers[0]}" "{layers[1]}") (net 1)'
        )
        assert board.count(old) == 1
        board = board.replace(old, new, 1)

    old_inner_route = (
        '  (segment (start 12 10) (end 18 10) (width 0.2) (layer "In1.Cu") (net 1)\n'
        '    (uuid "0cb56d89-43de-49f1-a1b9-ad70c1048e3b"))'
    )
    new_inner_route = (
        '  (segment (start 12 10) (end 15 10) (width 0.2) (layer "In1.Cu") (net 1)\n'
        '    (uuid "0cb56d89-43de-49f1-a1b9-ad70c1048e3b"))\n'
        "  (via buried (at 15 10) (size 0.6) (drill 0.3) "
        '(layers "In1.Cu" "In2.Cu") (net 1)\n'
        '    (uuid "aaaaaaa0-0000-4000-8000-000000000021"))\n'
        '  (segment (start 15 10) (end 18 10) (width 0.2) (layer "In2.Cu") (net 1)\n'
        '    (uuid "aaaaaaa0-0000-4000-8000-000000000022"))'
    )
    assert board.count(old_inner_route) == 1
    board = board.replace(old_inner_route, new_inner_route, 1)

    old_outer_route = (
        '  (segment (start 18 10) (end 20 10) (width 0.2) (layer "F.Cu") (net 1)\n'
        '    (uuid "ed1a8efb-0d14-4361-bdf9-9ca32bc4cd58"))'
    )
    new_outer_route = (
        '  (segment (start 18 10) (end 20 10) (width 0.2) (layer "F.Cu") (net 1)\n'
        '    (uuid "ed1a8efb-0d14-4361-bdf9-9ca32bc4cd58"))\n'
        '  (segment (start 12 10) (end 18 10) (width 0.2) (layer "B.Cu") (net 1)\n'
        '    (uuid "aaaaaaa0-0000-4000-8000-000000000023"))'
    )
    assert board.count(old_outer_route) == 1
    return board.replace(old_outer_route, new_outer_route, 1)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_four_layer_inner_route_open_review_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, requirements, settings = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "four-layer-controller-return",
                ("J1.1", "J2.1"),
                basis="Synthetic four-layer direct return requirement authored before export",
            ),
        ),
        pcb_source=(FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes(),
        gerber_layers=FOUR_LAYER_STACK,
        kicad_version=version,
        image=image,
    )
    assert settings.gerber_layers == FOUR_LAYER_STACK
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic four-layer source must be committed before export",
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
    assert electrical_report.status == "PASS", electrical_report.checks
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
    inner_copper = export_receipt.parent / "fabrication/controller-In1_Cu.gbr"
    board_sha256 = digest(board)
    d356_sha256 = digest(d356)
    native_inner_sha256 = digest(inner_copper)
    replace_copied_release_artifact(
        export_receipt,
        "fabrication/controller-In1_Cu.gbr",
        FIXTURE_ROOT / "fault-In1_Cu-open.gbr",
    )
    assert digest(inner_copper) != native_inner_sha256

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
    opens = tuple(
        item for item in cli_fault.topology.findings if item.code == "pcb.export_connectivity.open"
    )
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_A",)
    assert {"J1.1", "J2.1"} <= set(opens[0].contacts)
    assert sum(contact.startswith("via@") for contact in opens[0].contacts) == 2
    assert set(opens[0].layers) == set(FOUR_LAYER_STACK)
    inner_binding = next(
        binding
        for binding in cli_fault.source_bindings
        if binding.role == "copper_gerber" and binding.layer == "In1.Cu"
    )
    assert inner_binding.path == inner_copper.relative_to(root).as_posix()
    assert inner_binding.sha256 == digest(inner_copper)
    assert digest(board) == board_sha256
    assert digest(d356) == d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied inner-layer fault must retain committed board source identity",
        )
        == source
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_blind_via_span_does_not_join_board_wide_bypass_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    board_text = (FIXTURE_ROOT / "synthetic.kicad_pcb").read_text(encoding="utf-8")
    through_layer_pair = '(layers "F.Cu" "B.Cu")'
    assert board_text.count(through_layer_pair) == 2
    blind_board = board_text.replace(through_layer_pair, '(layers "F.Cu" "In1.Cu")')
    assert blind_board.count("(via (at") == 2
    blind_board = blind_board.replace("(via (at", "(via blind (at")
    blind_board = blind_board.rstrip()
    assert blind_board.endswith(")")
    blind_board = blind_board[:-1] + (
        '\n  (segment (start 12 10) (end 18 10) (width 0.2) (layer "B.Cu") (net 1)\n'
        '    (uuid "aaaaaaa0-0000-4000-8000-000000000010"))\n)\n'
    )

    root, requirements, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "blind-via-controller-return",
                ("J1.1", "J2.1"),
                basis="Synthetic blind-via return requirement authored before export",
            ),
        ),
        pcb_source=blind_board.encode("utf-8"),
        gerber_layers=FOUR_LAYER_STACK,
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic blind-via source must be committed before export",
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
    assert electrical_report.status == "PASS", electrical_report.checks
    snapshot_path = electrical_receipt.parent / "pcb-connectivity/snapshot.json"
    snapshot = read_model(snapshot_path, PcbConnectivitySnapshot)
    blind_vias = tuple(item for item in snapshot.vias if item.kind == "blind")
    assert len(blind_vias) == 2
    assert {(item.start_layer, item.end_layer) for item in blind_vias} == {("F.Cu", "In1.Cu")}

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
    assert cli_control.topology is not None
    assert RETURN_RULE not in {finding.rule_id for finding in cli_control.findings}
    assert digest(snapshot_path) in cli_control.topology.source_sha256s

    board = root / "projects/controller/kicad/controller.kicad_pcb"
    d356 = export_receipt.parent / "fabrication/board.d356"
    pth = export_receipt.parent / "fabrication/controller-PTH.drl"
    blind_drill = export_receipt.parent / "fabrication/controller-front-in1.drl"
    inner_copper = export_receipt.parent / "fabrication/controller-In1_Cu.gbr"
    board_sha256 = digest(board)
    d356_sha256 = digest(d356)
    assert "TF.FileFunction,Plated,1,4,PTH" in pth.read_text(encoding="ascii")
    assert "TF.FileFunction,Plated,1,2,Blind" in blind_drill.read_text(encoding="ascii")
    assert digest(blind_drill) in cli_control.topology.source_sha256s
    assert any(
        binding.role == "plated_drill"
        and binding.path == blind_drill.relative_to(root).as_posix()
        and binding.sha256 == digest(blind_drill)
        for binding in cli_control.source_bindings
    )
    native_inner_sha256 = digest(inner_copper)
    replace_copied_release_artifact(
        export_receipt,
        "fabrication/controller-In1_Cu.gbr",
        FIXTURE_ROOT / "fault-In1_Cu-open.gbr",
    )
    assert digest(inner_copper) != native_inner_sha256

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
    opens = tuple(
        item for item in cli_fault.topology.findings if item.code == "pcb.export_connectivity.open"
    )
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_A",)
    assert {"J1.1", "J2.1"} <= set(opens[0].contacts)
    assert sum(contact.startswith("via@") for contact in opens[0].contacts) == 2
    assert set(opens[0].layers) == {"F.Cu", "In1.Cu"}
    assert digest(board) == board_sha256
    assert digest(d356) == d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Blind-via copied export fault must retain committed source identity",
        )
        == source
    )


@pytest.mark.parametrize("endpoint_via_kind", ("blind", "micro"), ids=("buried", "micro"))
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_native_buried_and_micro_via_spans_bind_partial_drills_cli_mcp(
    tmp_path: Path,
    endpoint_via_kind: str,
    version: str,
    image: str,
) -> None:
    board_source = _partial_span_board(endpoint_via_kind)
    root, requirements, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "partial-via-through-control",
                ("J3.1", "J4.1"),
                basis="Synthetic through-hole control domain for partial-via regression",
                net="RETURN_B",
            ),
        ),
        pcb_source=board_source.encode("utf-8"),
        gerber_layers=FOUR_LAYER_STACK,
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic partial-via source must be committed before export",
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
    assert electrical_report.status == "PASS", electrical_report.checks
    snapshot = read_model(
        electrical_receipt.parent / "pcb-connectivity/snapshot.json",
        PcbConnectivitySnapshot,
    )
    assert sorted(via.kind for via in snapshot.vias) == sorted(
        (endpoint_via_kind, "buried", "blind")
    )
    assert {(via.start_layer, via.end_layer) for via in snapshot.vias} == {
        ("F.Cu", "In1.Cu"),
        ("In1.Cu", "In2.Cu"),
        ("F.Cu", "In2.Cu"),
    }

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
    assert cli_control.topology is not None
    assert RETURN_RULE not in {finding.rule_id for finding in cli_control.findings}

    fabrication = export_receipt.parent / "fabrication"
    expected_kinds = ("Blind", "Buried", "Blind")
    expected_functions = {
        ("Plated", "1", "2", expected_kinds[0]),
        ("Plated", "2", "3", expected_kinds[1]),
        ("Plated", "1", "3", expected_kinds[2]),
    }
    observed_functions: dict[tuple[str, ...], Path] = {}
    for drill_path in fabrication.glob("*.drl"):
        for line in drill_path.read_text(encoding="ascii").splitlines():
            if "TF.FileFunction," in line:
                function = tuple(line.split("TF.FileFunction,", 1)[1].strip().split(","))
                if function in expected_functions:
                    observed_functions[function] = drill_path
    assert set(observed_functions) == expected_functions
    source_bindings = {
        binding.path: binding
        for binding in cli_control.source_bindings
        if binding.role == "plated_drill"
    }
    for drill_path in observed_functions.values():
        relative = drill_path.relative_to(root).as_posix()
        assert source_bindings[relative].sha256 == digest(drill_path)
        assert digest(drill_path) in cli_control.topology.source_sha256s

    board = root / "projects/controller/kicad/controller.kicad_pcb"
    d356 = fabrication / "board.d356"
    board_sha256 = digest(board)
    d356_sha256 = digest(d356)
    inner_copper = fabrication / "controller-In1_Cu.gbr"
    inner_sha256 = digest(inner_copper)
    replace_copied_release_artifact(
        export_receipt,
        "fabrication/controller-In1_Cu.gbr",
        FIXTURE_ROOT / "fault-In1_Cu-open.gbr",
    )
    assert digest(inner_copper) != inner_sha256

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert OPEN_RULE in {item.rule_id for item in cli_fault.findings}
    assert RETURN_RULE not in {item.rule_id for item in cli_fault.findings}
    assert cli_fault.topology is not None
    opens = tuple(
        item for item in cli_fault.topology.findings if item.code == "pcb.export_connectivity.open"
    )
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_A",)
    assert {"J1.1", "J2.1"} <= set(opens[0].contacts)
    assert sum(contact.startswith("via@") for contact in opens[0].contacts) == 3
    assert "In1.Cu" in opens[0].layers
    assert digest(board) == board_sha256
    assert digest(d356) == d356_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied partial-via export fault must retain source identity",
        )
        == source
    )
