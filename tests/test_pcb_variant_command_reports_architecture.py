"""Source-bound command reports for named-variant PCB capture."""

from __future__ import annotations

import ast
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_netlist_evidence_models import (
    NativeNetlistCapture,
    NativeNetlistObservation,
)
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbVariantCommandReportArtifact,
    PcbVariantPopulationEvidence,
    PcbVariantProbeArtifact,
    PcbVariantProbeReceipt,
)
from kicad_tooling.hwrepo.pcb_variant_capture_freshness import (
    capture_variant_probe_snapshot,
    verify_variant_capture_outputs,
)
from tests.design_lint_fixtures.pcb_component_inventory import netlist

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]

ROOT = Path(__file__).resolve().parents[1]
HWREPO = ROOT / "kicad_tooling" / "hwrepo"


def _write_artifact(root: Path, relative: str, content: bytes) -> str:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return sha256(content).hexdigest()


def _capture_identities(
    root: Path,
) -> tuple[
    PcbVariantProbeReceipt,
    PcbVariantPopulationEvidence,
    NativeNetlistObservation,
]:
    probe_source_path = "build/native_pcb_variant_probe.py"
    probe_source_sha256 = _write_artifact(root, probe_source_path, b"captured probe source")
    request_path = "build/board-variant-request.json"
    request_sha256 = _write_artifact(root, request_path, b"captured probe request")
    snapshot_path = "build/board-variants.json"
    snapshot_sha256 = _write_artifact(root, snapshot_path, b"captured probe snapshot")
    probe_command_path = "build/board-variant-probe.command.json"
    probe_command_sha256 = _write_artifact(root, probe_command_path, b"probe command evidence")
    netlist_path = "build/netlist.xml"
    netlist_bytes = b"captured netlist bytes"
    netlist_sha256 = _write_artifact(root, netlist_path, netlist_bytes)
    command_names = (
        "build/netlist.command.json",
        "build/board-all.command.json",
        "build/board-fitted.command.json",
    )
    command_hashes = tuple(
        _write_artifact(root, path, path.encode("utf-8")) for path in command_names
    )
    all_positions = "build/board-all.csv"
    fitted_positions = "build/board-fitted.csv"
    all_sha256 = _write_artifact(root, all_positions, b"Reference,Value\nU1,probe\n")
    fitted_sha256 = _write_artifact(root, fitted_positions, b"Reference,Value\nU1,probe\n")
    return (
        PcbVariantProbeReceipt(
            probe=PcbVariantProbeArtifact(
                path=probe_source_path,
                sha256=probe_source_sha256,
            ),
            request=PcbVariantProbeArtifact(path=request_path, sha256=request_sha256),
            request_sha256_before_execution=request_sha256,
            snapshot=PcbVariantProbeArtifact(path=snapshot_path, sha256=snapshot_sha256),
            command=PcbVariantProbeArtifact(
                path=probe_command_path,
                sha256=probe_command_sha256,
            ),
        ),
        PcbVariantPopulationEvidence(
            variant="Assembly A",
            netlist_path=netlist_path,
            netlist_sha256=netlist_sha256,
            netlist_command_path=command_names[0],
            netlist_command_sha256=command_hashes[0],
            board_all_positions_path=all_positions,
            board_all_positions_sha256=all_sha256,
            board_all_command_path=command_names[1],
            board_all_command_sha256=command_hashes[1],
            board_fitted_positions_path=fitted_positions,
            board_fitted_positions_sha256=fitted_sha256,
            board_fitted_command_path=command_names[2],
            board_fitted_command_sha256=command_hashes[2],
        ),
        NativeNetlistObservation(
            capture=NativeNetlistCapture(
                path=(root / netlist_path).resolve(),
                content=netlist_bytes,
                sha256=netlist_sha256,
            ),
            netlist=netlist(),
        ),
    )


def _import_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        f"{'.' * node.level}{node.module or ''}"
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }


def test_command_report_freshness_is_checked_before_complete_coverage() -> None:
    owner = HWREPO / "pcb_variant_capture_freshness.py"
    capture_path = HWREPO / "pcb_variant_population_capture.py"
    probe_path = HWREPO / "pcb_variant_presence_probe.py"
    command_path = HWREPO / "pcb_variant_native_command.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert len(capture_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(probe_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(command_path.read_text(encoding="utf-8").splitlines()) < 500
    assert ".pcb_variant_capture_freshness" in _import_modules(capture_path)
    assert ".pcb_variant_presence_probe" in _import_modules(capture_path)
    assert ".native_netlist_evidence" in _import_modules(owner)
    assert ".pcb_variant_position_export" in _import_modules(owner)
    assert ".pcb_variant_population_capture" not in _import_modules(owner)
    assert ".contracts" in _import_modules(owner)
    probe_tree = ast.parse(probe_path.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module is None
        and any(alias.name == "pcb_variant_native_command" for alias in node.names)
        for node in probe_tree.body
    )
    assert ".pcb_variant_population_capture" not in _import_modules(probe_path)
    assert ".pcb_variant_population_capture" not in _import_modules(command_path)

    capture = ast.parse(capture_path.read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(capture) if isinstance(node, ast.Call)]
    freshness_line = next(
        node.lineno
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "verify_variant_capture_outputs"
    )
    complete_line = next(
        node.lineno
        for node in calls
        if isinstance(node.func, ast.Name)
        and node.func.id == "PcbVariantPopulationCoverage"
        and any(
            keyword.arg == "status"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value == "COMPLETE"
            for keyword in node.keywords
        )
    )
    assert freshness_line < complete_line


def test_command_report_artifacts_do_not_change_evidence_wire_shape(tmp_path: Path) -> None:
    _, evidence, _ = _capture_identities(tmp_path)

    assert evidence.command_report_artifacts == (
        PcbVariantCommandReportArtifact(
            path=evidence.netlist_command_path,
            sha256=evidence.netlist_command_sha256,
        ),
        PcbVariantCommandReportArtifact(
            path=evidence.board_all_command_path,
            sha256=evidence.board_all_command_sha256,
        ),
        PcbVariantCommandReportArtifact(
            path=evidence.board_fitted_command_path,
            sha256=evidence.board_fitted_command_sha256,
        ),
    )
    assert "command_report_artifacts" not in evidence.model_dump()


def test_presence_snapshot_is_parsed_from_its_digested_stable_bytes(tmp_path: Path) -> None:
    path = tmp_path / "build" / "board-variants.json"
    content = (
        b'{"schema_version":"1","board_sha256":"'
        + b"a" * 64
        + b'","project_sha256":"'
        + b"b" * 64
        + b'","variants":[{"name":"Assembly A","present_on_board":true}]}'
    )
    path.parent.mkdir(parents=True)
    path.write_bytes(content)

    captured = capture_variant_probe_snapshot(tmp_path, path)

    assert captured.artifact.path == "build/board-variants.json"
    assert captured.artifact.sha256 == sha256(content).hexdigest()
    assert captured.snapshot.variants[0].name == "Assembly A"
    assert captured.snapshot.variants[0].present_on_board is True


def test_malformed_presence_snapshot_retains_its_exact_artifact_identity(
    tmp_path: Path,
) -> None:
    path = tmp_path / "build" / "board-variants.json"
    content = b'{"schema_version":"1", malformed'
    path.parent.mkdir(parents=True)
    path.write_bytes(content)

    captured = capture_variant_probe_snapshot(tmp_path, path)

    assert captured.artifact.path == "build/board-variants.json"
    assert captured.artifact.sha256 == sha256(content).hexdigest()
    assert captured.snapshot is None
    assert captured.issue is not None
    assert "malformed" in captured.issue


@pytest.mark.parametrize(
    "artifact_path",
    (
        "build/board-variant-probe.command.json",
        "build/netlist.command.json",
        "build/board-all.command.json",
        "build/board-fitted.command.json",
    ),
)
def test_changed_command_reports_block_variant_capture_outputs(
    tmp_path: Path,
    artifact_path: str,
) -> None:
    probe_receipt, evidence, observation = _capture_identities(tmp_path)
    verify_variant_capture_outputs(tmp_path, probe_receipt, (observation,), (evidence,))

    (tmp_path / artifact_path).write_bytes(b"changed after command capture")
    with pytest.raises(ValueError, match="Variant command report changed"):
        verify_variant_capture_outputs(tmp_path, probe_receipt, (observation,), (evidence,))


@pytest.mark.parametrize(
    "artifact_path",
    (
        "build/native_pcb_variant_probe.py",
        "build/board-variant-request.json",
        "build/board-variants.json",
    ),
    ids=("probe-source", "probe-request", "presence-snapshot"),
)
def test_changed_probe_artifacts_block_variant_capture_outputs(
    tmp_path: Path,
    artifact_path: str,
) -> None:
    probe_receipt, evidence, observation = _capture_identities(tmp_path)
    verify_variant_capture_outputs(tmp_path, probe_receipt, (observation,), (evidence,))

    (tmp_path / artifact_path).write_bytes(b"changed after probe capture")
    with pytest.raises(ValueError, match="Variant probe artifact changed"):
        verify_variant_capture_outputs(tmp_path, probe_receipt, (observation,), (evidence,))


def test_probe_request_receipt_matches_pre_execution_identity(tmp_path: Path) -> None:
    probe_receipt, evidence, observation = _capture_identities(tmp_path)
    mismatched_receipt = probe_receipt.model_copy(
        update={"request_sha256_before_execution": "f" * 64}
    )

    with pytest.raises(ValueError, match="differs from its pre-execution capture"):
        verify_variant_capture_outputs(tmp_path, mismatched_receipt, (observation,), (evidence,))
