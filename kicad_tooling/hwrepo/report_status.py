"""Shared status contracts for reports whose outcome is closed over issues."""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal, TypeVar

IssueT = TypeVar("IssueT")


def require_pass_fail_status_matches_issues(
    status: Literal["PASS", "FAIL"], issues: Collection[IssueT], report_kind: str
) -> None:
    """Require passing reports to be issue-free and failed reports to retain an issue."""
    if (status == "PASS") != (not issues):
        raise ValueError(f"{report_kind} status must match whether issues were recorded")
