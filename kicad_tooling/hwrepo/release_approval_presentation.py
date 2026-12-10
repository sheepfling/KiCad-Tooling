"""Render manifest-authored release status and approval without identity claims."""

from __future__ import annotations

from html import escape
from typing import Literal, TypeAlias

from .release_contract_models import ReleaseApproval, ReleaseStatus
from .verification_history_models import HistoryReleaseStatus

ReleaseApprovalSummaryStatus: TypeAlias = ReleaseStatus | HistoryReleaseStatus | None


def render_release_approval_summary(
    manifest_status: ReleaseApprovalSummaryStatus,
    approval: ReleaseApproval | None,
    identity_authentication: Literal["NOT_PROVIDED"] = "NOT_PROVIDED",
    *,
    include_status: bool = True,
    include_identity_authentication: bool = True,
) -> str:
    """Describe authored release fields separately from computed readiness and identity."""
    if manifest_status is None:
        status = "not captured by this receipt"
        approval_text = "Approval record not captured by this receipt"
    elif manifest_status in {"NOT_SELECTED", "MISSING", "UNAVAILABLE"}:
        status = manifest_status
        approval_text = "Approval record unavailable from the selected manifest"
    elif approval is None:
        status = manifest_status
        approval_text = "No named approval record is declared in the selected manifest"
    else:
        status = manifest_status
        mechanical = approval.mechanical_reviewer or "not named"
        authority = approval.release_authority or "not named"
        evidence = ", ".join(approval.evidence) or "none"
        approval_text = (
            "Named approval record: "
            f"electrical reviewer {approval.electrical_reviewer}; "
            f"mechanical reviewer {mechanical}; integrator {approval.integrator}; "
            f"release authority {authority}; date {approval.approved_at.isoformat()}; "
            f"evidence {evidence}"
        )
    identity = (
        f"Approval identity authentication: {identity_authentication}; "
        "repository-authored names are not authenticated identities"
    )
    parts = [escape(approval_text)]
    if include_status:
        parts.insert(0, f"Manifest-authored release status: {escape(status)}")
    if include_identity_authentication:
        parts.append(escape(identity))
    return " · ".join(parts)
