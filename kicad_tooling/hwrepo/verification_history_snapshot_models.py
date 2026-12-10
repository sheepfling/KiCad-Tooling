"""In-memory typed records shared by verification-history capabilities."""

from __future__ import annotations

from dataclasses import dataclass

from .findings_view_models import FindingsViewReport
from .native_project_validation_models import ValidationSummary
from .project_verification_report_models import ProjectVerificationReport
from .review_overview_models import ReviewOverviewReport
from .verification_history_models import HistoryEvidence, HistorySnapshot


@dataclass(frozen=True, slots=True)
class SavedSnapshot:
    """Loaded overview and source-bound receipts used across history views."""

    identity: HistorySnapshot
    overview: ReviewOverviewReport
    evidence: tuple[HistoryEvidence, ...]
    native: ValidationSummary | None
    findings: FindingsViewReport | None
    verification: ProjectVerificationReport | None
