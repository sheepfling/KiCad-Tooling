"""Render an ordered history of manually saved supplier offers."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.supplier_timeline import build_supplier_timeline
from .hwrepo.supplier_timeline_models import SupplierTimelinePointSelection


def _point(value: str) -> SupplierTimelinePointSelection:
    label, separator, snapshot = value.partition("=")
    if not separator or not label or not snapshot:
        raise ValueError("--snapshot must use LABEL=PATH")
    return SupplierTimelinePointSelection(label=label, snapshot=snapshot)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--project", required=True)
    parser.add_argument("--parts-receipt", type=Path, required=True)
    parser.add_argument(
        "--snapshot",
        action="append",
        required=True,
        metavar="LABEL=PATH",
        help="Append a saved sourcing snapshot in timeline order; provide 3 to 32",
    )
    parser.add_argument("--as-of", required=True, help="Review date, YYYY-MM-DD")
    parser.add_argument("--max-age-days", type=int, required=True)
    parser.add_argument("--output", type=Path, help="Fresh ignored build/ directory")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        points = tuple(_point(item) for item in args.snapshot)
        report = build_supplier_timeline(
            args.root,
            args.project,
            args.parts_receipt,
            points,
            date.fromisoformat(args.as_of),
            args.max_age_days,
            args.output,
        )
    except (OSError, ValueError, TypeError) as exc:
        print(f"Supplier timeline could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(f"Supplier timeline: {report.project_id}")
        print(f"  Points: {len(report.points)}; offer series: {len(report.series)}")
        print(f"  Currency scopes: {', '.join(report.currencies) or 'none'}")
        print(f"Open: {report.output_directory}/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
