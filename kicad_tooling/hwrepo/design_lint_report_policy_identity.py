"""Validate report-level project policy identity against captured evaluation evidence."""

from __future__ import annotations

from typing import Protocol

from .design_lint_report_evidence_validation import (
    ProjectPolicySourceIdentity,
)
from .model_primitives import Digest, Identifier, RepositoryPath


def project_policy_identity_from_report_fields(
    *,
    project_id: Identifier,
    project_manifest_sha256: Digest | None,
    policy_path: RepositoryPath | None,
    policy_sha256: Digest | None,
) -> ProjectPolicySourceIdentity | None:
    """Restore one grouped policy identity from the stable report fields."""
    values = (project_manifest_sha256, policy_path, policy_sha256)
    if all(value is None for value in values):
        return None
    if project_manifest_sha256 is None or policy_path is None or policy_sha256 is None:
        raise ValueError("Project manifest and lint-policy identity must be supplied together")
    return ProjectPolicySourceIdentity(
        project_id=project_id,
        project_manifest_sha256=project_manifest_sha256,
        policy_path=policy_path,
        policy_sha256=policy_sha256,
    )


class _ReportPolicyIdentityContext(Protocol):
    """Fields used to reconstruct a report's selected-project policy identity."""

    project_id: str
    project_manifest_sha256: Digest | None
    policy_path: RepositoryPath | None
    policy_sha256: Digest | None


def require_report_project_policy_identity(
    report: _ReportPolicyIdentityContext,
    identity: ProjectPolicySourceIdentity | None,
) -> _ReportPolicyIdentityContext:
    """Require the report to retain the policy identity supplied by evaluation."""
    if identity is None:
        return report
    if identity.project_id != report.project_id:
        raise ValueError("Report policy identity must belong to the selected project")
    current = project_policy_identity_from_report_fields(
        project_id=report.project_id,
        project_manifest_sha256=report.project_manifest_sha256,
        policy_path=report.policy_path,
        policy_sha256=report.policy_sha256,
    )
    if current != identity:
        raise ValueError("Report omitted or changed the project policy identity from evaluation")
    return report
