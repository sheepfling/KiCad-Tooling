"""Export a searchable atlas for one retained native project netlist."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .hwrepo.connectivity_atlas import build_connectivity_atlas
from .hwrepo.layout import default_project_root


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--project", required=True, help="Exact project ID")
    parser.add_argument("--native-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Fresh directory under ignored build/")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = build_connectivity_atlas(args.root, args.project, args.native_summary, args.output)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Connectivity atlas could not finish: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        connected = sum(pin.state == "CONNECTED" for pin in report.pins)
        unconnected = len(report.pins) - connected
        print(
            f"Connectivity atlas: {report.project_id} "
            f"({len({pin.net for pin in report.pins if pin.net is not None})} nets, "
            f"{connected} connected pins, {unconnected} unconnected pins)"
        )
        print(f"Open: {report.output_directory}/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
