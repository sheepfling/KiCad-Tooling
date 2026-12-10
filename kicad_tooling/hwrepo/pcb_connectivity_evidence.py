"""Validate retained native PCB connectivity against current project inputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contract_coach import pinned_image
from .contracts import read_model, repo_path
from .electrical import selected_config
from .electrical_charts import checked_artifact
from .electrical_view_evidence import ElectricalViewEvidence
from .evidence import digest
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_connectivity_status import PcbConnectivityEvidenceStatus
from .pcb_return_path_capture import expected_probe_sha256, native_pcb_command_matches
from .project_models import ProjectConfig


@dataclass(frozen=True, slots=True)
class PcbConnectivityEvidence:
    """One validated retained snapshot and its exact source identities."""

    snapshot: PcbConnectivitySnapshot | None
    snapshot_path: Path | None
    probe_path: Path | None
    command_path: Path | None
    snapshot_sha256: str | None
    native_command_sha256: str | None
    probe_sha256: str | None
    native_status: PcbConnectivityEvidenceStatus
    issues: tuple[str, ...]


def load_pcb_connectivity_evidence(
    evidence: ElectricalViewEvidence, config_override: ProjectConfig | None = None
) -> PcbConnectivityEvidence:
    """Load and freshness-check a snapshot already bound by an electrical receipt."""
    relative = "pcb-connectivity/snapshot.json"
    if relative not in evidence.analysis.artifacts_sha256:
        return PcbConnectivityEvidence(
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "UNREVIEWED",
            ("No retained native PCB connectivity snapshot is available.",),
        )
    snapshot_path = checked_artifact(evidence.directory, evidence.analysis, relative)
    snapshot = read_model(snapshot_path, PcbConnectivitySnapshot)
    probe_relative = "pcb-connectivity/native_pcb_probe.py"
    command_relative = "pcb-connectivity/native.command.json"
    if probe_relative not in evidence.analysis.artifacts_sha256:
        raise ValueError("Retained PCB snapshot has no source-bound native probe copy")
    if command_relative not in evidence.analysis.artifacts_sha256:
        raise ValueError("Retained PCB snapshot has no native command receipt")
    probe_path = checked_artifact(evidence.directory, evidence.analysis, probe_relative)
    command_path = checked_artifact(evidence.directory, evidence.analysis, command_relative)
    command = read_model(command_path, CommandEvidence)
    if evidence.analysis.commands.get("pcb-connectivity") != command:
        raise ValueError("Electrical report and native PCB command receipt differ")
    config = config_override or selected_config(evidence.root, evidence.analysis.project_id)
    if config.project_id != evidence.analysis.project_id:
        raise ValueError("PCB evidence project config belongs to another project")
    board = repo_path(evidence.root, config.project).with_suffix(".kicad_pcb")
    try:
        current_board_sha256 = digest(board)
        current_probe_sha256 = expected_probe_sha256()
        image = pinned_image(config.image)
    except (OSError, ValueError):
        current_board_sha256 = ""
        current_probe_sha256 = ""
        image = ""
    command_matches = native_pcb_command_matches(command, config)
    current = (
        evidence.source_status == "CURRENT"
        and current_board_sha256 == snapshot.board_sha256
        and current_probe_sha256 == snapshot.probe_sha256
        and digest(probe_path) == snapshot.probe_sha256
        and snapshot.kicad_version == config.kicad_version
        and snapshot.image == image
        and command_matches
        and snapshot.zones_refilled
    )
    native_status = (
        evidence.source_status
        if evidence.source_status in {"UNKNOWN", "UNAVAILABLE"}
        else "CURRENT"
        if current
        else "STALE"
    )
    issues = (
        ()
        if current
        else (
            "Retained PCB copper is historical or does not match the current board, probe, or toolchain.",
        )
    )
    return PcbConnectivityEvidence(
        snapshot,
        snapshot_path,
        probe_path,
        command_path,
        digest(snapshot_path),
        digest(command_path),
        snapshot.probe_sha256,
        native_status,
        issues,
    )
