"""Build source-bound BLOCKED reports when project inspection cannot finish."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contract_coach_models import ContractCoachReport
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_report_evidence_validation import ProjectPolicySourceIdentity
from .design_lint_report_models import DesignLintReport
from .design_lint_report_policy_identity import require_report_project_policy_identity
from .design_lint_report_status_models import (
    ProjectInspectionAbortEvidence,
    ProjectInspectionExceptionKind,
    ProjectInspectionStage,
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from .design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
    PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION,
    PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION,
    PCB_DRU_RULE_REPORT_SCHEMA_VERSION,
)
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan


@dataclass(frozen=True, slots=True)
class ProjectInspectionAbortReportInput:
    """Evidence already captured when source-bound inspection stops."""

    project_id: str
    native_summary: Path
    stage: ProjectInspectionStage
    coach: ContractCoachReport | None
    policy: DesignLintPolicy | None
    project_policy_identity: ProjectPolicySourceIdentity | None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None
    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None


def blocked_report_for_inspection_failure(
    evidence: ProjectInspectionAbortReportInput,
    exception: OSError | ValueError | StopIteration,
) -> DesignLintReport:
    """Keep an aborted inspection explicit and preserve only captured evidence."""
    exception_kind: ProjectInspectionExceptionKind
    if isinstance(exception, OSError):
        exception_kind = "OSError"
    elif isinstance(exception, ValueError):
        exception_kind = "ValueError"
    else:
        exception_kind = "StopIteration"
    status_issue_projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=(str(exception),),
                cause_code="project_inspection_aborted",
                project_inspection_abort=ProjectInspectionAbortEvidence(
                    stage=evidence.stage,
                    exception_kind=exception_kind,
                ),
            ),
        )
    )
    report_policy_identity = (
        evidence.project_policy_identity if evidence.policy is not None else None
    )
    coach = evidence.coach
    return require_report_project_policy_identity(
        DesignLintReport(
            schema_version=(
                PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION
                if evidence.pcb_drc_exclusion_report_source_scan is not None
                else (
                    PCB_DRU_RULE_REPORT_SCHEMA_VERSION
                    if evidence.pcb_dru_rule_report_source_scan is not None
                    else (
                        CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION
                        if evidence.pcb_drc_global_severity_source_scan is None
                        else PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION
                    )
                )
            ),
            status="BLOCKED",
            project_id=evidence.project_id,
            source_hashes={} if coach is None else coach.source_hashes,
            project_manifest_sha256=(
                None
                if report_policy_identity is None
                else report_policy_identity.project_manifest_sha256
            ),
            policy_path=None
            if report_policy_identity is None
            else report_policy_identity.policy_path,
            policy_sha256=(
                None if report_policy_identity is None else report_policy_identity.policy_sha256
            ),
            rule_overrides=() if evidence.policy is None else evidence.policy.rules,
            native_summary=(
                str(evidence.native_summary) if coach is None else coach.native_summary
            ),
            native_status=None if coach is None else coach.native_status,
            pcb_drc_global_severity_source_scan=evidence.pcb_drc_global_severity_source_scan,
            pcb_dru_rule_report_source_scan=evidence.pcb_dru_rule_report_source_scan,
            pcb_drc_exclusion_report_source_scan=evidence.pcb_drc_exclusion_report_source_scan,
            status_basis=status_issue_projection.basis,
            issues=status_issue_projection.issues,
            next_actions=("Repair the project-owned policy or source inventory, then rerun lint.",),
        ),
        report_policy_identity,
    )
