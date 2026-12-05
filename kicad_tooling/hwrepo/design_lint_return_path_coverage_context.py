"""Read source-bound PCB return-path configuration for design lint."""

from __future__ import annotations

from pathlib import Path

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .contracts import repo_path
from .design_lint_return_path_coverage_models import PcbReturnPathCoverageConfiguration
from .electrical import load_analysis
from .evidence import digest
from .project_models import ProjectConfig


def pcb_return_path_coverage_configuration_from_project(
    root: Path,
    config: ProjectConfig,
    *,
    native_netlist_sha256: str | None,
) -> PcbReturnPathCoverageConfiguration:
    """Read whether the project requires PCB return-path evidence."""
    if config.electrical is None:
        return PcbReturnPathCoverageConfiguration(
            status="missing",
            native_netlist_sha256=native_netlist_sha256,
        )

    path = repo_path(root, config.electrical)
    before_sha256 = digest(path)
    contract = load_analysis(root, config)
    after_sha256 = digest(path)
    if before_sha256 != after_sha256:
        raise ValueError("Electrical requirements changed while reading PCB return coverage")
    if contract is None:
        raise ValueError("Electrical requirements disappeared while reading PCB return coverage")

    requirement = contract.pcb_return_paths
    if isinstance(requirement, AnalysisPending):
        status = "pending"
        reason = requirement.reason
    elif isinstance(requirement, AnalysisNotApplicable):
        status = "not_applicable"
        reason = requirement.reason
    else:
        status = "required"
        reason = None

    return PcbReturnPathCoverageConfiguration(
        status=status,
        electrical_requirements_path=config.electrical,
        electrical_requirements_sha256=after_sha256,
        native_netlist_sha256=native_netlist_sha256,
        reason=reason,
    )
