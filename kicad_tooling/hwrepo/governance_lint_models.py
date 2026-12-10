"""Typed outcome for authored project and catalog governance checks."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .report_status import require_pass_fail_status_matches_issues


class GovernanceLintReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["STATIC_GOVERNANCE_LINT"] = "STATIC_GOVERNANCE_LINT"
    projects: tuple[Identifier, ...]
    issues: tuple[NonEmptyText, ...]
    status: Literal["PASS", "FAIL"]

    @model_validator(mode="after")
    def validate_status_against_issues(self) -> Self:
        require_pass_fail_status_matches_issues(self.status, self.issues, "governance")
        return self
