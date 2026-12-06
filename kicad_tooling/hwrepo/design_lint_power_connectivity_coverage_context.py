"""Read source-bound power connectivity coverage configuration for design lint."""

from __future__ import annotations

from pathlib import Path

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .contracts import repo_path
from .design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from .electrical import load_analysis
from .evidence import digest
from .project_models import ProjectConfig


def power_connectivity_coverage_configuration_from_project(
    root: Path,
    config: ProjectConfig,
    *,
    native_netlist_sha256: str | None,
) -> PowerConnectivityCoverageConfiguration:
    """Read whether current source-authored power endpoint coverage is enabled."""
    if config.electrical is None:
        return PowerConnectivityCoverageConfiguration(
            status="missing",
            native_netlist_sha256=native_netlist_sha256,
            power_connectivity_configured=False,
        )

    path = repo_path(root, config.electrical)
    before_sha256 = digest(path)
    contract = load_analysis(root, config)
    after_sha256 = digest(path)
    if before_sha256 != after_sha256:
        raise ValueError("Electrical requirements changed while reading power coverage")
    if contract is None:
        raise ValueError("Electrical requirements disappeared while reading power coverage")

    coverage = contract.power_connectivity
    if isinstance(coverage, AnalysisPending):
        status = "pending"
        reason = coverage.reason
        input_coverage_mode = None
    elif isinstance(coverage, AnalysisNotApplicable):
        status = "not_applicable"
        reason = coverage.reason
        input_coverage_mode = None
    elif coverage is None:
        status = "unconfigured"
        reason = None
        input_coverage_mode = None
    elif coverage.component_power_input_coverage == "required":
        status = "required"
        reason = None
        input_coverage_mode = "component_power_input_coverage"
    elif coverage.component_supply_pin_coverage == "required":
        status = "required"
        reason = None
        input_coverage_mode = "component_supply_pin_coverage"
    else:
        status = "unconfigured"
        reason = None
        input_coverage_mode = None

    return PowerConnectivityCoverageConfiguration(
        status=status,
        electrical_requirements_path=config.electrical,
        electrical_requirements_sha256=after_sha256,
        native_netlist_sha256=native_netlist_sha256,
        input_coverage_mode=input_coverage_mode,
        component_power_output_coverage=(
            coverage.component_power_output_coverage
            if coverage is not None
            and not isinstance(coverage, (AnalysisPending, AnalysisNotApplicable))
            else "off"
        ),
        reason=reason,
        power_connectivity_configured=(
            coverage is not None
            and not isinstance(coverage, (AnalysisPending, AnalysisNotApplicable))
        ),
    )
