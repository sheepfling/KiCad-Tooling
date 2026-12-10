"""Recheck retained electrical evidence without executing a simulator or project code."""

from __future__ import annotations

from pathlib import Path

from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_artifact_access import (
    read_electrical_artifact_model,
    verify_electrical_artifact_inventory,
)
from .electrical_evidence_admission import admit_retained_electrical_evidence
from .electrical_evidence_closeout import verify_retained_electrical_evidence_closeout
from .electrical_evidence_contract_checks import retained_electrical_contract_checks
from .electrical_report_models import ElectricalAnalysisReport
from .electrical_simulation_cases import simulation_cases
from .electrical_simulation_replay import replay_retained_simulation_evidence
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_selection,
)
from .project_models import (
    ProjectKind,
    ProjectRecord,
)
from .release_contract_models import EvidenceFile
from .release_model_types import ReleaseClass
from .source_state_models import SourceState


def required_projects(
    root: Path,
    projects: tuple[ProjectRecord, ...],
    release_class: ReleaseClass,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> tuple[str, ...]:
    """Declared contracts always gate releases; buildable boards must declare one."""
    if project_configuration_selection is None:
        project_configuration_selection = capture_project_configuration_selection(
            root,
            tuple(project.id for project in projects),
        )
    project_configuration_selection.require_scope(
        tuple(project.id for project in projects),
        label="Electrical release requirements",
    )
    required: list[str] = []
    for project in projects:
        sources = project_configuration_selection.project(project.id)
        if sources is None:
            raise ValueError(f"Project configuration capture omits {project.id}")
        config = sources.config
        if config.electrical is not None:
            required.append(project.id)
        elif release_class is not ReleaseClass.ENGINEERING_REVIEW and config.kind in {
            ProjectKind.PCB,
            ProjectKind.SCHEMATIC,
        }:
            raise ValueError(
                f"{project.id}: build releases require reviewed electrical requirements; "
                f"run kicad-team electrical --project {project.id} --init and review applicability"
            )
    project_configuration_selection.require_current(
        root,
        label="Electrical release requirements",
    )
    return tuple(required)


def verify_electrical(
    root: Path,
    reference: EvidenceFile,
    source: SourceState,
    project_id: str,
    native: EvidenceFile,
    *,
    configuration_sources: ProjectConfigurationSources | None = None,
) -> ElectricalAnalysisReport:
    """Check source, exact cases, logs, decks and waveform coverage, including after restore."""
    admission = admit_retained_electrical_evidence(
        root,
        reference,
        source,
        project_id,
        configuration_sources=configuration_sources,
    )
    path = admission.report_receipt.path
    report = admission.report_receipt.report
    configuration_sources = admission.configuration_sources
    config = admission.config
    contract = admission.contract
    verify_electrical_artifact_inventory(path.parent, report)

    requirements = read_electrical_artifact_model(
        path.parent, report, "requirements.json", ElectricalAnalysisContract
    )
    if requirements.model != contract:
        raise ValueError("Retained electrical requirements differ from committed requirements")
    retained_replay = retained_electrical_contract_checks(
        root,
        config,
        contract,
        report,
        native,
        configuration_sources,
        path.parent,
    )
    checks = list(retained_replay.checks)
    cases = simulation_cases(contract)
    expected_commands: set[str] = {case.id for case in cases}
    if cases:
        expected_commands.add("version")
    if retained_replay.requires_pcb_connectivity:
        expected_commands.add("pcb-connectivity")
    if set(report.commands) != expected_commands:
        raise ValueError("Electrical evidence command inventory differs from required cases")
    simulation_replay = replay_retained_simulation_evidence(
        root=root,
        artifact_directory=path.parent,
        report=report,
        expected_version=contract.ngspice_version,
        cases=cases,
    )
    checks.extend(simulation_replay.checks)
    if (
        tuple(checks) != report.checks
        or not checks
        or any(row.status not in {"PASS", "NOT_APPLICABLE"} for row in checks)
    ):
        raise ValueError("Retained electrical checks fail or omit reviewed requirements")
    verify_retained_electrical_evidence_closeout(
        root=root,
        report_reference=reference,
        native_reference=native,
        admission=admission,
        native_netlist_identity=retained_replay.native_netlist_identity,
    )
    return report
