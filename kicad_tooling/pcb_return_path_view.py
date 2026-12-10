"""Export an authored PCB return domain with retained copper evidence."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.pcb_return_path_view import build_pcb_return_path_view


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--domain-id", required=True)
    parser.add_argument("--output", type=Path, help="Fresh directory under ignored build/")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = build_pcb_return_path_view(args.root, args.receipt, args.domain_id, args.output)
    except (OSError, ValueError, TypeError) as exc:
        print(f"PCB return-path view could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(f"PCB return domain: {report.domain_id} ({report.status})")
        print(f"Open: {report.output_directory}/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
