"""Compare two saved measured traces with explicit time alignment."""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.measured_comparison import compare_measured_series


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--project", required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--channel", required=True)
    parser.add_argument("--alignment", choices=("absolute", "elapsed"), required=True)
    parser.add_argument("--interpolation", choices=("linear",))
    parser.add_argument(
        "--max-gap-s", type=Decimal, help="Maximum adjacent-sample interpolation gap"
    )
    parser.add_argument("--baseline-capture", type=Path, help="Project-owned baseline capture JSON")
    parser.add_argument(
        "--candidate-capture", type=Path, help="Project-owned candidate capture JSON"
    )
    parser.add_argument(
        "--requirement", type=Path, help="Shared project-owned voltage envelope JSON"
    )
    parser.add_argument("--output", type=Path, help="Fresh directory under ignored build/")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = compare_measured_series(
            args.root,
            args.project,
            args.baseline,
            args.candidate,
            args.channel,
            args.alignment,
            args.output,
            baseline_capture=args.baseline_capture,
            candidate_capture=args.candidate_capture,
            requirement=args.requirement,
            interpolation=args.interpolation,
            max_gap_s=args.max_gap_s,
        )
    except (OSError, ValueError) as exc:
        print(f"Measured comparison could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(f"Measured comparison: {report.source_status}; {report.overlap}")
        if report.acceptance is not None:
            print(f"  Authored voltage acceptance: {report.acceptance.status}")
        print(f"Receipt: {report.output_directory}")
    return 1 if report.acceptance is not None and report.acceptance.status == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
