"""Replay mapped power copper checks from retained native evidence."""

from collections.abc import Callable
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contracts import read_model, repo_path
from .electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from .evidence import digest
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_path_capture import expected_probe_sha256, native_pcb_command_matches
from .power_path_copper import power_path_copper_checks
from .power_path_models import PowerPathMap
from .project_models import ProjectConfig, ProjectKind


def retained_power_copper_checks(
    root: Path,
    config: ProjectConfig,
    mapping: PowerPathMap,
    netlist: NetlistContract | None,
    report: ElectricalAnalysisReport,
    artifact: Callable[[str], Path],
    *,
    access_probes: bool,
) -> tuple[ElectricalCheck, ...]:
    """Validate the retained command and probe before recomputing copper checks."""
    snapshot = retained_power_copper_snapshot(config, report, artifact, access_probes=access_probes)
    return power_path_copper_checks(
        mapping,
        netlist,
        snapshot,
        board_sha256=digest(repo_path(root, config.project).with_suffix(".kicad_pcb")),
        kicad_version=config.kicad_version,
        image=config.image,
        probe_sha256=expected_probe_sha256(),
    )


def retained_power_copper_snapshot(
    config: ProjectConfig,
    report: ElectricalAnalysisReport,
    artifact: Callable[[str], Path],
    *,
    access_probes: bool,
) -> PcbConnectivitySnapshot:
    """Bind retained native PCB evidence to its command and probe source."""
    if config.kind is not ProjectKind.PCB:
        raise ValueError("Power-path copper requirements need an authoritative PCB project")
    probe = artifact("pcb-connectivity/native_pcb_probe.py")
    snapshot = read_model(artifact("pcb-connectivity/snapshot.json"), PcbConnectivitySnapshot)
    command = read_model(artifact("pcb-connectivity/native.command.json"), CommandEvidence)
    if (
        report.commands.get("pcb-connectivity") != command
        or not native_pcb_command_matches(command, config, access_probes=access_probes)
        or digest(probe) != expected_probe_sha256()
        or digest(probe) != snapshot.probe_sha256
        or snapshot.kicad_version != config.kicad_version
    ):
        raise ValueError("Power-path copper native command, version or probe source differs")
    return snapshot
