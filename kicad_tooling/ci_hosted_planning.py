"""Scope hosted CI work and publish GitHub Actions outputs."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from .hwrepo.impact_models import (
    ImpactFullScopeRequest,
    ImpactGitDiffRequest,
    ImpactManualSelectionRequest,
    ImpactPlan,
)
from .hwrepo.impact_planning import plan_impact


def write_action_outputs(values: Mapping[str, str]) -> None:
    """Append single-line values to the GitHub Actions output file when present."""
    destination = os.environ.get("GITHUB_OUTPUT")
    if destination is None:
        return
    with Path(destination).open("a", encoding="utf-8") as stream:
        for key, value in values.items():
            if "\n" in value or "\r" in value:
                raise ValueError(f"Multiline GitHub output is not allowed: {key}")
            stream.write(f"{key}={value}\n")


def plan_scope(
    root: Path,
    *,
    event: str,
    base: str | None,
    focus: str,
    value: str | None,
    exclude_tag: str | None,
    shard: str | None,
    head: str = "HEAD",
) -> ImpactPlan:
    """Use the same typed impact planner for PRs, branch diffs and manual cohorts."""
    if event == "pull_request":
        if not base:
            raise ValueError("Pull-request planning requires a base commit")
        if focus != "full" or value or exclude_tag:
            raise ValueError("Pull-request planning uses its Git diff, not manual focus inputs")
        return plan_impact(root, ImpactGitDiffRequest(base=base, head=head, shard=shard))
    if focus == "branch":
        if not value:
            raise ValueError("Branch focus requires the base branch or commit in value")
        if exclude_tag:
            raise ValueError("exclude_tag is available only with project/product/tag focus")
        return plan_impact(root, ImpactGitDiffRequest(base=value, head=head, shard=shard))
    if focus in {"project", "product", "tag"}:
        if not value:
            raise ValueError(f"{focus} focus requires a value")
        if focus == "project":
            request = ImpactManualSelectionRequest(
                selector="project", value=value, exclude_tag=exclude_tag or None, shard=shard
            )
        elif focus == "product":
            request = ImpactManualSelectionRequest(
                selector="product", value=value, exclude_tag=exclude_tag or None, shard=shard
            )
        else:
            request = ImpactManualSelectionRequest(
                selector="tag", value=value, exclude_tag=exclude_tag or None, shard=shard
            )
        return plan_impact(root, request)
    if focus == "full":
        if value or exclude_tag:
            raise ValueError("Full focus does not take a value or exclude_tag")
        return plan_impact(root, ImpactFullScopeRequest(shard=shard))
    raise ValueError(f"Unknown CI focus: {focus}")
