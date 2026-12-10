"""Admit and evaluate report-bound PCB evidence during electrical replay."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .command_evidence_models import CommandEvidence
from .contracts import repo_path
from .electrical_artifact_access import (
    ElectricalArtifactBytes,
    ElectricalArtifactModel,
    read_electrical_artifact,
    read_electrical_artifact_model,
)
from .electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_path_capture import expected_probe_sha256, native_pcb_command_matches
from .pcb_return_path_checks import pcb_return_path_checks
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_test_access_board import (
    PcbTestAccessBoardCapture,
    PcbTestAccessBoardUnavailable,
    capture_pcb_test_access_board,
)
from .pcb_test_access_models import PcbAccessProbeRequestSet, TestAccessAnalysis
from .project_models import ProjectConfig, ProjectKind


@dataclass(frozen=True, slots=True)
class _RetainedPcbConnectivityArtifacts:
    """One capture of each native PCB artifact shared by replay checks."""

    probe_source: ElectricalArtifactBytes
    snapshot: ElectricalArtifactModel[PcbConnectivitySnapshot]
    command: ElectricalArtifactModel[CommandEvidence]


@dataclass(frozen=True, slots=True)
class PcbRetainedReplayResult:
    """Ordered PCB checks and admitted probe evidence for the report coordinator."""

    checks: tuple[ElectricalCheck, ...]
    access_probe_snapshot: PcbConnectivitySnapshot | None
    requires_pcb_connectivity: bool


def _capture_pcb_connectivity_artifacts(
    artifact_directory: Path, report: ElectricalAnalysisReport
) -> _RetainedPcbConnectivityArtifacts:
    """Capture report-bound native PCB inputs once, in their established order."""
    probe_source = read_electrical_artifact(
        artifact_directory, report, "pcb-connectivity/native_pcb_probe.py"
    )
    snapshot = read_electrical_artifact_model(
        artifact_directory,
        report,
        "pcb-connectivity/snapshot.json",
        PcbConnectivitySnapshot,
    )
    command = read_electrical_artifact_model(
        artifact_directory,
        report,
        "pcb-connectivity/native.command.json",
        CommandEvidence,
    )
    return _RetainedPcbConnectivityArtifacts(
        probe_source=probe_source,
        snapshot=snapshot,
        command=command,
    )


def capture_current_board_source(
    *,
    root: Path,
    config: ProjectConfig,
    return_paths: PcbReturnPathsAnalysis | AnalysisNotApplicable | AnalysisPending,
    test_access: TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    access_probe_requests: PcbAccessProbeRequestSet | None,
) -> PcbTestAccessBoardCapture | None:
    """Capture current PCB bytes once when any retained PCB check needs them."""
    match return_paths:
        case PcbReturnPathsAnalysis():
            return_paths_need_board = True
        case AnalysisNotApplicable() | AnalysisPending():
            return_paths_need_board = False

    test_access_needs_board = (
        test_access is not None
        and test_access.mode == "required"
        and test_access.pcb_accessibility.mode == "required"
    )
    if (
        not (
            return_paths_need_board or access_probe_requests is not None or test_access_needs_board
        )
        or config.kind is not ProjectKind.PCB
    ):
        return None

    board_path = repo_path(root, config.project).with_suffix(".kicad_pcb")
    capture = capture_pcb_test_access_board(board_path)
    match capture:
        case PcbTestAccessBoardUnavailable(detail=detail):
            raise ValueError(f"Could not inspect the configured KiCad 10 PCB source: {detail}")
        case PcbTestAccessBoardCapture():
            return capture


def replay_retained_pcb_evidence(
    *,
    config: ProjectConfig,
    report: ElectricalAnalysisReport,
    artifact_directory: Path,
    return_paths: PcbReturnPathsAnalysis | AnalysisNotApplicable | AnalysisPending,
    access_probe_requests: PcbAccessProbeRequestSet | None,
    board_capture: PcbTestAccessBoardCapture | None,
) -> PcbRetainedReplayResult:
    """Recheck retained PCB evidence against its admitted current board capture."""
    checks: list[ElectricalCheck] = []
    access_probe_snapshot: PcbConnectivitySnapshot | None = None
    connectivity: _RetainedPcbConnectivityArtifacts | None = None
    requires_pcb_connectivity = access_probe_requests is not None
    match return_paths:
        case PcbReturnPathsAnalysis():
            requires_pcb_connectivity = True
            if config.kind is not ProjectKind.PCB:
                raise ValueError("PCB return-path requirements need an authoritative PCB project")
            connectivity = _capture_pcb_connectivity_artifacts(artifact_directory, report)
            snapshot = connectivity.snapshot.model
            command = connectivity.command.model
            expected_probe_digest = expected_probe_sha256()
            if (
                report.commands.get("pcb-connectivity") != command
                or not native_pcb_command_matches(
                    command,
                    config,
                    access_probes=access_probe_requests is not None,
                )
                or connectivity.probe_source.sha256 != expected_probe_digest
                or connectivity.probe_source.sha256 != snapshot.probe_sha256
            ):
                raise ValueError("PCB connectivity command or probe source evidence differs")
            assert board_capture is not None
            checks.extend(
                pcb_return_path_checks(
                    return_paths,
                    snapshot,
                    board_sha256=board_capture.sha256,
                    kicad_version=config.kicad_version,
                    image=config.image,
                    probe_sha256=expected_probe_digest,
                )
            )
        case AnalysisNotApplicable(reason=reason):
            checks.append(
                ElectricalCheck(
                    id="pcb-return-paths",
                    status="NOT_APPLICABLE",
                    detail=reason,
                )
            )
        case AnalysisPending():
            raise ValueError("PCB return-path requirements remain pending")

    if access_probe_requests is not None:
        if config.kind is not ProjectKind.PCB:
            raise ValueError("PCB probe-envelope requirements need an authoritative PCB project")
        request_capture = read_electrical_artifact_model(
            artifact_directory,
            report,
            "pcb-connectivity/access-probe-requests.json",
            PcbAccessProbeRequestSet,
        )
        if request_capture.model != access_probe_requests:
            raise ValueError("Retained native PCB probe requests differ from current requirements")
        if board_capture is None:
            raise ValueError("Current PCB test-access source capture is missing")
        if connectivity is None:
            connectivity = _capture_pcb_connectivity_artifacts(artifact_directory, report)

        snapshot = connectivity.snapshot.model
        command = connectivity.command.model
        expected_probe_digest = expected_probe_sha256()
        if (
            report.commands.get("pcb-connectivity") != command
            or not native_pcb_command_matches(command, config, access_probes=True)
            or connectivity.probe_source.sha256 != expected_probe_digest
            or connectivity.probe_source.sha256 != snapshot.probe_sha256
            or snapshot.board_sha256 != board_capture.sha256
            or snapshot.kicad_version != config.kicad_version
            or snapshot.image != config.image
            or not snapshot.zones_refilled
            or snapshot.access_probe_requests_sha256 != request_capture.sha256
        ):
            raise ValueError(
                "PCB probe-envelope evidence differs from its board, request, or native toolchain"
            )
        access_probe_snapshot = snapshot

    return PcbRetainedReplayResult(
        checks=tuple(checks),
        access_probe_snapshot=access_probe_snapshot,
        requires_pcb_connectivity=requires_pcb_connectivity,
    )
