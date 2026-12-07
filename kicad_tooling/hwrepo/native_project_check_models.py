"""Typed requests and response summaries for native project checks."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import model_validator

from .governance_lint_models import GovernanceLintReport
from .model_primitives import Identifier, NonEmptyText, RepositoryPath, StrictModel
from .product_models import ProductPolicyReport
from .repository_policy_models import RepositoryPolicyReport


class NativeProjectCheckRequest(StrictModel):
    """Output scope, selected project set and exact KiCad command."""

    output: Path
    cli: str = "kicad-cli"
    project_ids: tuple[Identifier, ...] | None = None


class ProjectCheckSummary(StrictModel):
    id: Identifier
    status: Literal["PASS", "REVIEW", "FAIL"]
    summary: RepositoryPath


class CheckAllSummary(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["KICAD_CLI_ALL_PROJECTS"] = "KICAD_CLI_ALL_PROJECTS"
    governance: GovernanceLintReport
    repository: RepositoryPolicyReport
    product_policy: ProductPolicyReport
    projects: tuple[ProjectCheckSummary, ...]
    status: Literal["PASS", "REVIEW", "FAIL"]

    @model_validator(mode="after")
    def review_status_requires_schema_v2(self) -> CheckAllSummary:
        has_review = any(item.status == "REVIEW" for item in self.projects)
        if self.schema_version == "1" and (self.status == "REVIEW" or has_review):
            raise ValueError("Review statuses require native check summary schema version 2")
        has_blocker = (
            self.governance.status != "PASS"
            or self.repository.status != "PASS"
            or self.product_policy.status != "PASS"
            or not self.projects
            or any(item.status == "FAIL" for item in self.projects)
        )
        expected = "FAIL" if has_blocker else "REVIEW" if has_review else "PASS"
        if self.status != expected:
            raise ValueError(f"Native check summary status must match its rows: {expected}")
        return self


class McpNativeScopeReport(StrictModel):
    """MCP envelope for a native scope with an explicit review-only gate state."""

    schema_version: Literal["1", "2"] = "2"
    build_authorized: Literal[False] = False
    status: Literal["PASS", "REVIEW", "FAIL"]
    run_directory: NonEmptyText
    report: CheckAllSummary

    @model_validator(mode="after")
    def review_status_requires_schema_v2(self) -> McpNativeScopeReport:
        if self.schema_version == "1" and self.status == "REVIEW":
            raise ValueError("Review status requires MCP native-scope schema version 2")
        if self.status != self.report.status:
            raise ValueError("MCP native-scope status must match its native check summary")
        return self
