"""Typed requests and response summaries for native project checks."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from .governance_lint_models import GovernanceLintReport
from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .product_models import ProductPolicyReport
from .repository_policy_models import RepositoryPolicyReport


class NativeProjectCheckRequest(StrictModel):
    """Output scope, selected project set and exact KiCad command."""

    output: Path
    cli: str = "kicad-cli"
    project_ids: tuple[Identifier, ...] | None = None


class ProjectCheckSummary(StrictModel):
    id: Identifier
    status: Literal["PASS", "FAIL"]
    summary: RepositoryPath
    summary_sha256: Digest | None = None


class CheckAllSummary(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["KICAD_CLI_ALL_PROJECTS"] = "KICAD_CLI_ALL_PROJECTS"
    governance: GovernanceLintReport
    repository: RepositoryPolicyReport
    product_policy: ProductPolicyReport
    projects: tuple[ProjectCheckSummary, ...]
    status: Literal["PASS", "FAIL"]

    @model_validator(mode="after")
    def require_summary_digests_for_schema_two(self) -> Self:
        if self.schema_version == "2" and any(
            project.summary_sha256 is None for project in self.projects
        ):
            raise ValueError("Schema-v2 project checks require each summary digest")
        return self

    @model_validator(mode="after")
    def passing_status_matches_checks(self) -> Self:
        if self.schema_version != "2" or self.status != "PASS":
            return self
        stages = (
            ("governance", self.governance.status),
            ("repository", self.repository.status),
            ("product policy", self.product_policy.status),
            *((f"project {project.id}", project.status) for project in self.projects),
        )
        unfinished = tuple(name for name, status in stages if status != "PASS")
        if unfinished or not self.projects:
            reasons = unfinished + (("projects",) if not self.projects else ())
            raise ValueError(
                "Schema-v2 native summary cannot pass with incomplete checks: " + ", ".join(reasons)
            )
        return self
