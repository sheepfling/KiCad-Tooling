"""Replay direct power copper requirements from retained native evidence."""

from collections.abc import Callable
from pathlib import Path

from .contracts import repo_path
from .electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from .evidence import digest
from .netlist_contract_models import NetlistContract
from .pcb_return_path_capture import expected_probe_sha256
from .power_connectivity_copper import direct_power_copper_checks
from .power_connectivity_models import PowerConnectivityAnalysis
from .power_copper_evidence import power_copper_evidence_matches
from .power_path_copper_replay import retained_power_copper_snapshot
from .project_models import ProjectConfig


def retained_direct_power_copper_checks(
    root: Path,
    config: ProjectConfig,
    spec: PowerConnectivityAnalysis,
    netlist: NetlistContract | None,
    report: ElectricalAnalysisReport,
    artifact: Callable[[str], Path],
    *,
    access_probes: bool,
) -> tuple[ElectricalCheck, ...]:
    """Validate retained native evidence and recompute direct rail checks."""
    snapshot = retained_power_copper_snapshot(config, report, artifact, access_probes=access_probes)
    return direct_power_copper_checks(
        spec,
        netlist,
        snapshot,
        evidence_valid=power_copper_evidence_matches(
            snapshot,
            board_sha256=digest(repo_path(root, config.project).with_suffix(".kicad_pcb")),
            kicad_version=config.kicad_version,
            image=config.image,
            probe_sha256=expected_probe_sha256(),
        ),
    )
