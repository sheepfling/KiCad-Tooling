"""Explain which project lanes a Git change needs, with conservative fallback."""

from __future__ import annotations

import argparse
from pathlib import Path

from .hwrepo.impact_models import ImpactPlan
from .hwrepo.impact_planning import (
    changed_paths as _changed_paths,
)
from .hwrepo.impact_planning import (
    impact_plan_request_from_options,
)
from .hwrepo.impact_planning import (
    plan_impact as _plan_impact,
)
from .hwrepo.impact_planning import (
    resolve_commit as _resolve_commit,
)
from .hwrepo.layout import default_project_root


def resolve_commit(root: Path, value: str) -> str:
    """Compatibility export for the commit resolver owned by the planner service."""
    return _resolve_commit(root, value)


def changed_paths(root: Path, base: str, head: str) -> tuple[str, ...]:
    """Compatibility export for changed-path collection owned by the planner service."""
    return _changed_paths(root, base, head)


def build_plan(
    root: Path,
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
) -> ImpactPlan:
    """Compatibility adapter that maps the established CLI API into a typed request."""
    request = impact_plan_request_from_options(
        base=base,
        head=head,
        paths=paths,
        full=full,
        select_project=select_project,
        select_tag=select_tag,
        select_product=select_product,
        exclude_tag=exclude_tag,
        shard=shard,
    )
    return _plan_impact(root, request)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--base", help="Base commit for a Git diff")
    source.add_argument(
        "--path",
        action="append",
        dest="paths",
        help="Plan one changed repository path directly; may be repeated",
    )
    source.add_argument("--full", action="store_true", help="Request complete acceptance")
    source.add_argument("--select-project", help="Request one project lane")
    source.add_argument("--select-tag", help="Request lanes with one metadata tag")
    source.add_argument("--select-product", help="Request all member lanes of one product")
    parser.add_argument("--exclude-tag", help="Remove tagged lanes from a manual selection")
    parser.add_argument("--shard", help="One-based partial project shard INDEX/COUNT")
    parser.add_argument("--head", default="HEAD", help="Head commit (default: HEAD)")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        plan = build_plan(
            root,
            base=args.base,
            head=args.head,
            paths=None if args.paths is None else tuple(args.paths),
            full=args.full,
            select_project=args.select_project,
            select_tag=args.select_tag,
            select_product=args.select_product,
            exclude_tag=args.exclude_tag,
            shard=args.shard,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    if args.format == "json":
        print(plan.model_dump_json())
    else:
        print(f"Impact: {plan.scope.upper()}")
        print("Projects: " + (", ".join(plan.projects) or "none"))
        print("Documentation changed: " + ("yes" if plan.docs_changed else "no"))
        for reason in plan.reasons:
            print(f"Reason: {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
