"""Evaluate project-owned ignore dates without consulting the system clock."""

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride


def validate_review_day(value: str | None) -> str | None:
    """Accept only canonical ISO calendar dates."""
    if value is not None and date.fromisoformat(value).isoformat() != value:
        raise ValueError("Review dates must use YYYY-MM-DD")
    return value


def decision_expired(
    ignore: "DesignLintIgnore | DesignLintRuleOverride", review_date: str | None
) -> bool:
    """An ignore remains valid through its explicitly reviewed calendar day."""
    return (
        ignore.valid_through is not None
        and review_date is not None
        and review_date > ignore.valid_through
    )
