"""Release approval checks bound to captured team and governance sources."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import MappingProxyType

from .discovery import load_registry_snapshot
from .governance_records import (
    GovernanceRecordDocument,
    read_governance_record_document,
    require_governance_document_current,
    reviewers_are_independent,
)
from .policy_issue_models import PolicyIssue
from .project_models import ProjectKind, ProjectRecord
from .release_contract_models import ReleaseManifest, ReleaseStatus
from .release_model_types import ReleaseClass
from .release_policy_inputs import ReleasePolicyInputs, capture_release_policy_inputs


@dataclass(frozen=True, slots=True)
class ReleaseApprovalReview:
    """Approval findings and the exact policy/assignment inputs used to produce them."""

    issues: tuple[PolicyIssue, ...]
    policy_inputs: ReleasePolicyInputs | None
    governance_records: Mapping[str, GovernanceRecordDocument]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "governance_records", MappingProxyType(dict(self.governance_records))
        )

    def require_current(self, root: Path) -> None:
        """Reject approval conclusions after a policy or governance assignment changes."""
        if self.policy_inputs is not None:
            self.policy_inputs.require_current(root)
        for document in self.governance_records.values():
            require_governance_document_current(root, document.source)


def _issue(location: str, message: str) -> PolicyIssue:
    return PolicyIssue(code="RELEASE_APPROVAL", location=location, message=message)


def _policy_inputs_for_approval(
    root: Path,
    captured: ReleasePolicyInputs | None,
) -> ReleasePolicyInputs:
    if captured is not None:
        return captured
    return capture_release_policy_inputs(
        root,
        load_registry_snapshot(root),
        capture_team_policy=True,
    )


def review_release_approval(
    root: Path,
    manifest: ReleaseManifest,
    projects: tuple[ProjectRecord, ...],
    artifact_ids: frozenset[str],
    effective_today: date,
    *,
    policy_inputs: ReleasePolicyInputs | None = None,
) -> ReleaseApprovalReview:
    """Check approval policy and reviewer assignments without reopening sources."""
    issues: list[PolicyIssue] = []
    governance_records: dict[str, GovernanceRecordDocument] = {}
    requires_approval = manifest.release_class is not ReleaseClass.ENGINEERING_REVIEW
    if requires_approval and manifest.status is not ReleaseStatus.APPROVED:
        issues.append(
            PolicyIssue(
                code="RELEASE_STATUS",
                location="status",
                message="Non-review releases must be approved",
            )
        )
    if requires_approval and manifest.approval is None:
        issues.append(_issue("approval", "Approval record is required"))

    approval = manifest.approval
    if approval is None:
        return ReleaseApprovalReview(tuple(issues), policy_inputs, governance_records)
    if not approval.evidence or not set(approval.evidence) <= artifact_ids:
        issues.append(_issue("approval", "Approval must reference retained artifacts"))
    if approval.approved_at > effective_today:
        issues.append(_issue("approval", "Approval date is in the future"))
    captured_policy_inputs = policy_inputs
    try:
        captured_policy_inputs = _policy_inputs_for_approval(root, policy_inputs)
        policy = captured_policy_inputs.require_team_policy().value
        actors = {
            actor.casefold()
            for actor in (
                approval.electrical_reviewer,
                approval.mechanical_reviewer,
                approval.integrator,
                approval.release_authority,
            )
            if actor is not None
        }
        if len(actors) < policy.minimum_actors:
            issues.append(_issue("approval", "Approval does not meet team actor policy"))
        if requires_approval:
            if approval.release_authority is None:
                issues.append(_issue("approval", "Named release authority is required"))
            for project in projects:
                if project.kind is ProjectKind.PCB and approval.mechanical_reviewer is None:
                    issues.append(_issue(project.id, "PCB release requires mechanical review"))
                if project.governance_record is None:
                    issues.append(_issue(project.id, "Governance assignment is missing"))
                    continue
                document = read_governance_record_document(root, project.governance_record)
                governance_records[project.id] = document
                governance = document.value
                for actor, allowed, role, is_independent_reviewer in (
                    (
                        approval.electrical_reviewer,
                        governance.reviewers,
                        "electrical reviewer",
                        True,
                    ),
                    (
                        approval.mechanical_reviewer,
                        governance.reviewers,
                        "mechanical reviewer",
                        True,
                    ),
                    (approval.integrator, governance.integrators, "integrator", False),
                    (
                        approval.release_authority,
                        governance.release_authorities,
                        "release authority",
                        False,
                    ),
                ):
                    if actor is not None and actor.casefold() not in {
                        name.casefold() for name in allowed
                    }:
                        issues.append(_issue(project.id, f"Unassigned {role}: {actor}"))
                    if (
                        policy.independent_review
                        and is_independent_reviewer
                        and actor is not None
                        and not reviewers_are_independent(governance.authors, (actor,))
                    ):
                        issues.append(
                            _issue(
                                project.id,
                                f"Project author cannot serve as independent {role}: {actor}",
                            )
                        )
    except (OSError, ValueError) as exc:
        issues.append(_issue("approval", str(exc)))

    return ReleaseApprovalReview(
        issues=tuple(issues),
        policy_inputs=captured_policy_inputs,
        governance_records=governance_records,
    )
