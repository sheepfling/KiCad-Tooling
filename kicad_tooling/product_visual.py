"""Explore one authored product variant's assembly and connections offline."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.product_visual import build_product_visual


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--product", required=True)
    parser.add_argument("--variant", required=True)
    parser.add_argument(
        "--electrical-receipt",
        action="append",
        default=[],
        metavar="PROJECT=PATH",
        help="Explicit retained electrical receipt for one related PCB project; repeatable",
    )
    parser.add_argument("--output", type=Path, help="Fresh directory under ignored build/")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        receipts = _parse_receipts(args.electrical_receipt)
        report = build_product_visual(
            args.root,
            args.product,
            args.variant,
            args.output,
            electrical_receipts=receipts,
        )
    except (OSError, ValueError) as exc:
        print(f"Product visual review could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(f"Product visual review: {report.status}")
        print(f"Board endpoint observations: {report.observation_status}")
        print(
            f"Observed pads with nets: {sum(item.status == 'OBSERVED' for item in report.harness_endpoint_observations)}"
        )
        print(f"Receipt: {report.output_directory}")
    return 0


def _parse_receipts(values: Iterable[str]) -> Mapping[str, Path]:
    receipts: dict[str, Path] = {}
    for value in values:
        project_id, separator, path = value.partition("=")
        if not separator or not project_id or not path:
            raise ValueError("Electrical receipts use PROJECT=PATH")
        if project_id in receipts:
            raise ValueError(f"Electrical receipt selected more than once for project {project_id}")
        receipts[project_id] = Path(path)
    return receipts


if __name__ == "__main__":
    raise SystemExit(main())
