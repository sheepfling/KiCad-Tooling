"""Review source-bound explicit assignments against the native schematic export."""

from pathlib import Path

from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_pcb_netclass_net_evidence import (
    NetclassNetCandidate,
    NetclassNetEvidence,
    NetclassNetScan,
)
from .netlist_contract_models import NetlistContract
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_net_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    observed: NetlistContract,
    snapshot: DesignLintConnectivitySnapshot,
) -> tuple[NetclassNetCandidate, ...]:
    """Compare exact names for projects with a verified schematic netlist."""
    if (
        config.kicad_version not in {"10.0.0", "10.0.5"}
        or not observed.nets
        or snapshot.coverage != "COMPLETE"
        or snapshot.kicad_version != config.kicad_version
        or snapshot.toolchain_image != config.image
        or snapshot.project_id != config.project_id
        or dict(snapshot.source_hashes) != dict(source_hashes)
    ):
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassNetScan(source, observed, snapshot)
    return tuple(
        NetclassNetCandidate.from_source(NetclassNetEvidence(scan, assignment))
        for assignment in sorted(scan.missing)
    )
