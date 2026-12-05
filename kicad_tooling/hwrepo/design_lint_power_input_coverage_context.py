"""Read source-bound power-input coverage configuration for design lint."""

from __future__ import annotations

from pathlib import Path

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .contracts import repo_path
from .design_lint_power_input_coverage_models import PowerInputCoverageConfiguration
from .electrical import load_analysis
from .evidence import digest
from .project_models import ProjectConfig


def power_input_coverage_configuration_from_project(
    root: Path,
    config: ProjectConfig,
    *,
    native_netlist_sha256: str | None,
) -> PowerInputCoverageConfiguration:
    """Read whether the project has authored component or connector power coverage."""
    if config.electrical is None:
        return PowerInputCoverageConfiguration(
            status="missing",
            native_netlist_sha256=native_netlist_sha256,
            power_connectivity_configured=False,
        )

    path = repo_path(root, config.electrical)
    before_sha256 = digest(path)
    contract = load_analysis(root, config)
    after_sha256 = digest(path)
    if before_sha256 != after_sha256:
        raise ValueError("Electrical requirements changed while reading power-input coverage")
    if contract is None:
        raise ValueError("Electrical requirements disappeared while reading power-input coverage")

    coverage = contract.power_connectivity
    if isinstance(coverage, AnalysisPending):
        status = "pending"
        reason = coverage.reason
        coverage_mode = None
    elif isinstance(coverage, AnalysisNotApplicable):
        status = "not_applicable"
        reason = coverage.reason
        coverage_mode = None
    elif coverage is None:
        status = "unconfigured"
        reason = None
        coverage_mode = None
    elif coverage.component_power_input_coverage == "required":
        status = "required"
        reason = None
        coverage_mode = "component_power_input_coverage"
    elif coverage.component_supply_pin_coverage == "required":
        status = "required"
        reason = None
        coverage_mode = "component_supply_pin_coverage"
    else:
        status = "unconfigured"
        reason = None
        coverage_mode = None

    return PowerInputCoverageConfiguration(
        status=status,
        electrical_requirements_path=config.electrical,
        electrical_requirements_sha256=after_sha256,
        native_netlist_sha256=native_netlist_sha256,
        coverage_mode=coverage_mode,
        reason=reason,
        power_connectivity_configured=(
            coverage is not None
            and not isinstance(coverage, (AnalysisPending, AnalysisNotApplicable))
        ),
    )
