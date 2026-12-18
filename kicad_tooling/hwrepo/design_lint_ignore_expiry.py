"""Evaluate project-owned ignore dates without consulting the system clock."""

from .design_lint_finding_models import DesignLintIgnore


def ignore_expired(ignore: DesignLintIgnore, review_date: str | None) -> bool:
    """An ignore remains valid through its explicitly reviewed calendar day."""
    return (
        ignore.valid_through is not None
        and review_date is not None
        and review_date > ignore.valid_through
    )
