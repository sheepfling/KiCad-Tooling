"""Shared changed-path planning operation for CLI, MCP, and hosted CI."""

from __future__ import annotations

import re
from pathlib import Path
from typing import assert_never

from ..git import run_git_bytes, run_git_text
from .impact import plan_paths
from .impact_models import (
    ImpactExplicitPathsRequest,
    ImpactFullScopeRequest,
    ImpactGitDiffRequest,
    ImpactManualSelectionRequest,
    ImpactPlan,
    ImpactPlanRequest,
)
from .selection import ProjectSelector, resolve_project_ids
from .sharding import shard_projects


def resolve_commit(root: Path, value: str) -> str:
    """Resolve a commit-ish after Git's option boundary before using it in a diff."""
    result = run_git_text(
        root,
        "rev-parse",
        "--verify",
        "--end-of-options",
        value + "^{commit}",
        check=False,
    )
    commit = result.stdout.strip()
    if result.returncode or re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit) is None:
        raise ValueError(f"Cannot resolve commit reference {value!r}: {result.stderr.strip()}")
    return commit


def changed_paths(root: Path, base: str, head: str) -> tuple[str, ...]:
    """Include both sides of renames; resolved commit IDs prevent option injection."""
    base_commit = resolve_commit(root, base)
    head_commit = resolve_commit(root, head)
    result = run_git_bytes(
        root,
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--name-only",
        "-z",
        "--no-renames",
        base_commit,
        head_commit,
        "--",
        check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"Cannot determine changed paths: {detail}")
    return tuple(path for path in result.stdout.decode("utf-8").split("\0") if path)


def impact_plan_request_from_options(
    *,
    base: str | None = None,
    head: str = "HEAD",
    paths: tuple[str, ...] | None = None,
    full: bool = False,
    select_project: str | None = None,
    select_tag: str | None = None,
    select_product: str | None = None,
    exclude_tag: str | None = None,
    shard: str | None = None,
) -> ImpactPlanRequest:
    """Adapt the established flat CLI/MCP options to one explicit request scope."""
    selector_values = (select_project, select_tag, select_product)
    manual_selection = any(value is not None for value in selector_values)
    modes = sum(
        (
            base is not None,
            paths is not None,
            full,
            *(value is not None for value in selector_values),
        )
    )
    if modes != 1:
        raise ValueError(
            "Choose exactly one of base, paths, full or a manual project/tag/product selector"
        )
    if exclude_tag and not manual_selection:
        raise ValueError("exclude_tag requires a manual project, tag or product selection")
    if base is not None:
        return ImpactGitDiffRequest(base=base, head=head, shard=shard)
    if paths is not None:
        return ImpactExplicitPathsRequest(paths=paths, shard=shard)
    if full:
        return ImpactFullScopeRequest(shard=shard)
    if select_project is not None:
        if not select_project:
            raise ValueError("Manual selector value must not be empty")
        return ImpactManualSelectionRequest(
            selector="project",
            value=select_project,
            exclude_tag=exclude_tag or None,
            shard=shard,
        )
    if select_tag is not None:
        if not select_tag:
            raise ValueError("Manual selector value must not be empty")
        return ImpactManualSelectionRequest(
            selector="tag",
            value=select_tag,
            exclude_tag=exclude_tag or None,
            shard=shard,
        )
    if select_product is not None:
        if not select_product:
            raise ValueError("Manual selector value must not be empty")
        return ImpactManualSelectionRequest(
            selector="product",
            value=select_product,
            exclude_tag=exclude_tag or None,
            shard=shard,
        )
    raise AssertionError("Validated impact-plan options did not select a request scope")


def plan_impact(root: Path, request: ImpactPlanRequest) -> ImpactPlan:
    """Plan one typed changed-path or manual-selection scope without running checks."""
    match request:
        case ImpactGitDiffRequest():
            plan = plan_paths(root, changed_paths(root, request.base, request.head))
        case ImpactExplicitPathsRequest():
            plan = plan_paths(root, request.paths)
        case ImpactFullScopeRequest():
            plan = plan_paths(root, ())
            plan = plan.model_copy(update={"reasons": ("Full run requested",)})
        case ImpactManualSelectionRequest():
            selector = ProjectSelector(
                project_ids=(request.value,) if request.selector == "project" else (),
                tags=(request.value,) if request.selector == "tag" else (),
                product_ids=(request.value,) if request.selector == "product" else (),
                excluded_tags=(request.exclude_tag,) if request.exclude_tag else (),
            )
            plan = ImpactPlan(
                scope="focused",
                projects=resolve_project_ids(root, selector),
                changed_paths=(),
                reasons=(f"Manual {request.selector} selector: {request.value}",),
            )
        case _:
            assert_never(request)
    if request.shard is not None:
        projects = shard_projects(plan.projects, request.shard)
        plan = plan.model_copy(
            update={
                "scope": "focused",
                "projects": projects,
                "reasons": (*plan.reasons, f"Partial project shard {request.shard}"),
            }
        )
    return plan
