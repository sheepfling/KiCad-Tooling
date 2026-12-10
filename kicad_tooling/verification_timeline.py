"""Create a timeline from explicitly ordered project review receipts."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.verification_timeline import build_verification_timeline
from .hwrepo.verification_timeline_models import (
    TimelinePointSelection,
)


def _labeled_path(value: str, option: str) -> tuple[str, str]:
    label, separator, path = value.partition("=")
    if not separator or not label or not path:
        raise ValueError(f"{option} must use LABEL=PATH")
    return label, path


def _associations(values: Iterable[str] | None, option: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values or []:
        label, path = _labeled_path(value, option)
        if label in result:
            raise ValueError(f"{option} repeats timeline label {label!r}")
        result[label] = path
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--project", required=True, help="Registered project ID")
    parser.add_argument(
        "--point",
        action="append",
        required=True,
        metavar="LABEL=OVERVIEW",
        help="Append an explicitly ordered saved overview; provide at least two",
    )
    parser.add_argument(
        "--release",
        action="append",
        metavar="LABEL=MANIFEST",
        help="Select a release manifest for a labeled point",
    )
    parser.add_argument(
        "--readiness",
        action="append",
        metavar="LABEL=RECEIPT",
        help="Select a saved readiness receipt for a labeled point",
    )
    parser.add_argument("--output", type=Path, help="Fresh ignored build/ output directory")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        selected_points = [_labeled_path(value, "--point") for value in args.point]
        labels = {label for label, _ in selected_points}
        releases = _associations(args.release, "--release")
        readiness = _associations(args.readiness, "--readiness")
        unexpected = (releases.keys() | readiness.keys()) - labels
        if unexpected:
            raise ValueError(
                f"Release or readiness selection has unknown label(s): {sorted(unexpected)}"
            )
        points = tuple(
            TimelinePointSelection(
                label=label,
                overview=overview,
                release=releases.get(label),
                readiness=readiness.get(label),
            )
            for label, overview in selected_points
        )
        report = build_verification_timeline(args.root, args.project, points, output=args.output)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Verification timeline could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(f"Verification timeline: {report.project_id}")
        print(f"  Points: {len(report.points)}; transitions: {len(report.transitions)}")
        print(f"Open: {report.output_directory}/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
