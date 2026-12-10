"""Select and admit retained electrical evidence against current project intent."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .electrical import bind_electrical_inputs, load_analysis, policy_issues
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_artifact_access import require_electrical_report_directory
from .electrical_report_models import ElectricalAnalysisReport
from .evidence import evidence_path, verify_source
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_models import ProjectConfig
from .release_contract_models import EvidenceFile
from .report_receipt_access import LoadedReportReceipt, read_report_receipt
from .source_state_models import SourceState


@dataclass(frozen=True, slots=True)
class ElectricalEvidenceAdmission:
    """Report receipt and current authored inputs admitted for retained replay."""

    report_receipt: LoadedReportReceipt[ElectricalAnalysisReport]
    configuration_sources: ProjectConfigurationSources
    config: ProjectConfig
    contract: ElectricalAnalysisContract


def admit_retained_electrical_evidence(
    root: Path,
    reference: EvidenceFile,
    source: SourceState,
    project_id: str,
    *,
    configuration_sources: ProjectConfigurationSources | None = None,
) -> ElectricalEvidenceAdmission:
    """Bind a saved electrical report to its release reference and current contract."""
    path = evidence_path(root, reference)
    report_receipt = read_report_receipt(path, ElectricalAnalysisReport)
    if report_receipt.sha256 != reference.sha256:
        raise ValueError("Electrical report changed during receipt capture")
    report = report_receipt.report
    require_electrical_report_directory(root, path.parent, report)
    verify_source(report.source, source)
    if report.project_id != project_id or report.status != "PASS":
        raise ValueError("Electrical report identifies a different project or did not pass")
    if configuration_sources is None:
        configuration_sources = capture_project_configuration_by_id(root, project_id)
    elif configuration_sources.project.id != project_id:
        raise ValueError("Electrical configuration capture belongs to a different project")
    configuration_sources.require_current(root, label="Retained electrical evidence configuration")
    if (
        report.project_configuration_identity is not None
        and report.project_configuration_identity != configuration_sources.identity
    ):
        raise ValueError("Electrical report used a different project configuration identity")
    config = configuration_sources.config
    contract = load_analysis(root, config)
    if contract is None:
        raise ValueError("Electrical requirements are missing")
    issues = policy_issues(root, config)
    if issues:
        raise ValueError("Electrical requirements are invalid: " + "; ".join(issues))
    bind_electrical_inputs(
        root,
        config,
        contract,
        report.input_sha256,
        mismatch_message="Electrical evidence inputs differ from reviewed source/model bindings",
    )
    return ElectricalEvidenceAdmission(
        report_receipt=report_receipt,
        configuration_sources=configuration_sources,
        config=config,
        contract=contract,
    )
