"""Human-readable hosted governance audit output."""

from __future__ import annotations

from .hosted_governance_models import HostedGovernanceReport


def format_text(report: HostedGovernanceReport) -> str:
    lines = [f"Hosted governance audit: {report.status}"]
    lines.append(f"Hosted controls: {report.hosted_controls_status}")
    if report.repository:
        lines.append(f"Repository: {report.repository}")
    if report.default_branch:
        lines.append(f"Default branch: {report.default_branch}")
    for check in report.checks:
        lines.append(f"  {check.id}: {check.status} ({check.observed})")
        if check.next_action:
            lines.append(f"    Next: {check.next_action}")
    lines.append(
        "Scope: read-only GitHub settings; no desktop, permission-drill, or hardware approval."
    )
    return "\n".join(lines)
