"""Build source-bound power-coverage context for focused heuristic tests."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_context import (
    power_connectivity_coverage_configuration_from_project,
)
from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

ELECTRICAL_PATH = "projects/controller/tests/electrical.json"
NATIVE_NETLIST_SHA256 = "a" * 64


def power_connectivity_coverage_configuration_from_contract(
    root: Path,
    power_connectivity: (
        PowerConnectivityAnalysis | AnalysisPending | AnalysisNotApplicable | None
    ),
) -> PowerConnectivityCoverageConfiguration:
    """Write a synthetic electrical contract and bind its native-netlist digest."""
    requirements_path = root / ELECTRICAL_PATH
    requirements_path.parent.mkdir(parents=True, exist_ok=True)
    contract = ElectricalAnalysisContract(
        project_id="controller",
        ngspice_version="synthetic-not-run",
        grounding=AnalysisPending(reason="Synthetic grounding review is pending"),
        power=AnalysisPending(reason="Synthetic power analysis is pending"),
        high_frequency=AnalysisPending(reason="Synthetic high-frequency analysis is pending"),
        power_connectivity=power_connectivity,
    )
    write_model(requirements_path, contract)
    config = ProjectConfig.model_construct(
        project_id="controller",
        kind=ProjectKind.PCB,
        electrical=ELECTRICAL_PATH,
    )
    return power_connectivity_coverage_configuration_from_project(
        root,
        config,
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )
