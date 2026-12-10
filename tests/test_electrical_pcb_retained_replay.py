"""Guard source-bound retained PCB replay ownership and single capture."""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.electrical_artifact_access import (
    ElectricalArtifactBytes,
    ElectricalArtifactModel,
)
from kicad_tooling.hwrepo.electrical_pcb_retained_replay import (
    capture_current_board_source,
    replay_retained_pcb_evidence,
)
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbAccessProbeObservation,
    PcbPadConnectivityObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_board import PcbTestAccessBoardCapture
from kicad_tooling.hwrepo.pcb_test_access_models import (
    ExcludedTestAccess,
    PcbAccessAnalysis,
    PcbAccessProbeRequest,
    PcbAccessProbeRequestSet,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as ElectricalTestAccessAnalysis,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_pcb_retained_replay.py"
COORDINATOR = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_contract_checks.py"
PROBE_SHA256 = "1" * 64
REQUEST_SHA256 = "2" * 64
BOARD_SHA256 = "3" * 64


def test_retained_pcb_replay_has_a_focused_owner_and_typed_handoff() -> None:
    owner_tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    coordinator_tree = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    definitions = {
        node.name
        for node in owner_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    imported = {
        item.name
        for node in coordinator_tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_pcb_retained_replay")
        for item in node.names
    }
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert {
        "PcbRetainedReplayResult",
        "_RetainedPcbConnectivityArtifacts",
        "_capture_pcb_connectivity_artifacts",
        "capture_current_board_source",
        "replay_retained_pcb_evidence",
    } <= definitions
    assert imported == {"capture_current_board_source", "replay_retained_pcb_evidence"}
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"read_electrical_artifact", "read_electrical_artifact_model"}
        for node in ast.walk(coordinator_tree)
    )
    for artifact_name in (
        "pcb-connectivity/native_pcb_probe.py",
        "pcb-connectivity/snapshot.json",
        "pcb-connectivity/native.command.json",
        "pcb-connectivity/access-probe-requests.json",
    ):
        assert (
            sum(
                isinstance(node, ast.Constant) and node.value == artifact_name
                for node in ast.walk(owner_tree)
            )
            == 1
        )


def test_return_and_probe_checks_share_report_bound_artifact_captures() -> None:
    config = ProjectConfig.model_construct(
        kind=ProjectKind.PCB,
        kicad_version="10.0.5",
        image="ghcr.io/example/kicad@sha256:" + "a" * 64,
        project="projects/example/board.kicad_pro",
    )
    command = CommandEvidence(
        argv=("docker", "run"),
        started_utc="2026-11-15T00:00:00Z",
        returncode=0,
    )
    snapshot = PcbConnectivitySnapshot(
        schema_version="4",
        board_sha256=BOARD_SHA256,
        kicad_version=config.kicad_version,
        image=config.image,
        probe_sha256=PROBE_SHA256,
        zones_refilled=True,
        pads=(
            PcbPadConnectivityObservation(
                pad="TP1.1",
                net="+3V3",
                footprint="TestPoint:TestPoint_Pad_D1.0mm",
                dnp=False,
                connected_pads=("TP1.1",),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
            ),
        ),
        net_ties=(),
        zones=(),
        vias=(),
        access_probe_observations=(
            PcbAccessProbeObservation(
                endpoint="TP1.1",
                side="front",
                target_net="+3V3",
                target_exposed=True,
                obstacle=None,
                obstacle_net=None,
                distance_nm=None,
            ),
        ),
        access_probe_requests_sha256=REQUEST_SHA256,
    )
    request_set = PcbAccessProbeRequestSet(
        requests=(PcbAccessProbeRequest(endpoint="TP1.1", net="+3V3", side="front"),)
    )
    return_paths = PcbReturnPathsAnalysis(
        basis="Synthetic return review",
        domains=(
            PcbReturnDomainRequirement(
                id="returns",
                basis="Synthetic exact pads",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J1.1", net="GND", footprint="Synthetic:Connector"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J2.1", net="GND", footprint="Synthetic:Connector"
                    ),
                ),
            ),
        ),
    )
    report = ElectricalAnalysisReport.model_construct(commands={"pcb-connectivity": command})
    board = PcbTestAccessBoardCapture(
        path=Path("project.kicad_pcb"), sha256=BOARD_SHA256, content=b"synthetic"
    )
    snapshot_capture = ElectricalArtifactModel(
        path=Path("snapshot.json"), sha256=REQUEST_SHA256, model=snapshot
    )
    command_capture = ElectricalArtifactModel(
        path=Path("native.command.json"), sha256=REQUEST_SHA256, model=command
    )
    request_capture = ElectricalArtifactModel(
        path=Path("access-probe-requests.json"), sha256=REQUEST_SHA256, model=request_set
    )
    reads: list[str] = []

    def read_bytes(_directory: Path, _report: ElectricalAnalysisReport, name: str):
        reads.append(name)
        return ElectricalArtifactBytes(
            path=Path(name), sha256=PROBE_SHA256, content=b"synthetic probe source"
        )

    def read_model(_directory, _report, name, model_type):
        reads.append(name)
        return {
            "pcb-connectivity/snapshot.json": snapshot_capture,
            "pcb-connectivity/native.command.json": command_capture,
            "pcb-connectivity/access-probe-requests.json": request_capture,
        }[name]

    board_reads: list[Path] = []

    def capture_board(path: Path):
        board_reads.append(path)
        return board

    return_check = ElectricalCheck(
        id="pcb-return-paths/returns/connectivity",
        status="PASS",
        detail="Synthetic native connectivity was admitted.",
    )
    with (
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.read_electrical_artifact",
            side_effect=read_bytes,
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.read_electrical_artifact_model",
            side_effect=read_model,
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.expected_probe_sha256",
            return_value=PROBE_SHA256,
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.native_pcb_command_matches",
            return_value=True,
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.pcb_return_path_checks",
            return_value=(return_check,),
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_pcb_retained_replay.capture_pcb_test_access_board",
            side_effect=capture_board,
        ),
    ):
        board_capture = capture_current_board_source(
            root=Path("checkout"),
            config=config,
            return_paths=return_paths,
            test_access=None,
            access_probe_requests=request_set,
        )
        result = replay_retained_pcb_evidence(
            config=config,
            report=report,
            artifact_directory=Path("receipt"),
            return_paths=return_paths,
            access_probe_requests=request_set,
            board_capture=board_capture,
        )

    assert Counter(reads) == Counter(
        {
            "pcb-connectivity/native_pcb_probe.py": 1,
            "pcb-connectivity/snapshot.json": 1,
            "pcb-connectivity/native.command.json": 1,
            "pcb-connectivity/access-probe-requests.json": 1,
        }
    )
    assert result.checks == (return_check,)
    assert result.access_probe_snapshot is snapshot
    assert board_capture is board
    assert result.requires_pcb_connectivity
    assert board_reads == [Path("checkout").resolve() / "projects/example/board.kicad_pcb"]


def test_required_test_access_captures_board_without_return_or_probe_checks() -> None:
    config = ProjectConfig.model_construct(
        kind=ProjectKind.PCB,
        project="projects/example/board.kicad_pro",
    )
    test_access = ElectricalTestAccessAnalysis(
        basis="Synthetic service access scope",
        decisions=(
            ExcludedTestAccess(
                mode="not_required",
                id="no-routine-probe",
                basis="Synthetic process review",
                net="GND",
                reason="No routine probe point is approved",
            ),
        ),
        pcb_accessibility=PcbAccessAnalysis(basis="Synthetic placed-pad review"),
    )
    board = PcbTestAccessBoardCapture(
        path=Path("project.kicad_pcb"), sha256=BOARD_SHA256, content=b"synthetic"
    )
    board_reads: list[Path] = []

    def capture_board(path: Path):
        board_reads.append(path)
        return board

    with patch(
        "kicad_tooling.hwrepo.electrical_pcb_retained_replay.capture_pcb_test_access_board",
        side_effect=capture_board,
    ):
        board_capture = capture_current_board_source(
            root=Path("checkout"),
            config=config,
            return_paths=AnalysisNotApplicable(
                mode="not_applicable", reason="No return-path requirement"
            ),
            test_access=test_access,
            access_probe_requests=None,
        )

    assert board_capture is board
    assert board_reads == [Path("checkout").resolve() / "projects/example/board.kicad_pcb"]


def test_pcb_replay_skips_current_board_capture_when_no_check_needs_it() -> None:
    config = ProjectConfig.model_construct(
        kind=ProjectKind.PCB,
        project="projects/example/board.kicad_pro",
    )
    with patch(
        "kicad_tooling.hwrepo.electrical_pcb_retained_replay.capture_pcb_test_access_board",
        side_effect=AssertionError("current PCB source is not required"),
    ):
        board_capture = capture_current_board_source(
            root=Path("checkout"),
            config=config,
            return_paths=AnalysisNotApplicable(
                mode="not_applicable", reason="No return-path requirement"
            ),
            test_access=None,
            access_probe_requests=None,
        )

    assert board_capture is None
