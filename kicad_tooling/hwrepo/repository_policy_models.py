"""Typed outcome for repository source and hygiene policy checks."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel
from .report_status import require_pass_fail_status_matches_issues


class RepositoryPolicyReport(StrictModel):
    lane: Literal["REPOSITORY_POLICY"] = "REPOSITORY_POLICY"
    status: Literal["PASS", "FAIL"]
    issues: tuple[NonEmptyText, ...]

    @model_validator(mode="after")
    def validate_status_against_issues(self) -> Self:
        require_pass_fail_status_matches_issues(self.status, self.issues, "repository policy")
        return self
