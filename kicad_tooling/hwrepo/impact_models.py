"""Typed results for fail-closed changed-path check planning."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field

from .model_primitives import Identifier, NonEmptyText, StrictModel


class ImpactPlan(StrictModel):
    """Fail-closed scope for a changed-path development check."""

    schema_version: Literal["1"] = "1"
    scope: Literal["docs", "focused", "full"]
    projects: tuple[Identifier, ...]
    changed_paths: tuple[str, ...]
    reasons: tuple[NonEmptyText, ...]
    docs_changed: bool = False


class ImpactGitDiffRequest(StrictModel):
    """Plan from a Git base and head pair."""

    scope: Literal["git_diff"] = "git_diff"
    base: str
    head: str = "HEAD"
    shard: str | None = None


class ImpactExplicitPathsRequest(StrictModel):
    """Plan from caller-supplied repository-relative paths."""

    scope: Literal["paths"] = "paths"
    paths: tuple[str, ...]
    shard: str | None = None


class ImpactFullScopeRequest(StrictModel):
    """Plan the full repository scope."""

    scope: Literal["full"] = "full"
    shard: str | None = None


class ImpactManualSelectionRequest(StrictModel):
    """Plan one project, product, or tag selection with optional exclusions."""

    scope: Literal["manual_selection"] = "manual_selection"
    selector: Literal["project", "product", "tag"]
    value: str
    exclude_tag: str | None = None
    shard: str | None = None


ImpactPlanRequest: TypeAlias = Annotated[
    ImpactGitDiffRequest
    | ImpactExplicitPathsRequest
    | ImpactFullScopeRequest
    | ImpactManualSelectionRequest,
    Field(discriminator="scope"),
]
