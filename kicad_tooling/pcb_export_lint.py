"""Review source-bound Gerber, drill, and IPC-D-356 PCB export connectivity."""

from __future__ import annotations

import argparse
from pathlib import Path

from .hwrepo.layout import default_project_root
from .hwrepo.pcb_gerber_x2_review import inspect_pcb_export_connectivity
from .hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport, PcbGerberX2ReviewRequest


def report_text(report: PcbGerberX2ReviewReport) -> str:
    """Render one readable summary while preserving the typed JSON report."""
    lines = [
        f"{report.status}: PCB export connectivity for {report.project_id}",
        f"Rules evaluated: {sum(mode != 'off' for mode in report.rule_modes.values())}; findings: {len(report.findings)}.",
    ]
    for rule_id, mode in sorted(report.rule_modes.items()):
        lines.append(f"- {rule_id}: {mode}")
    for finding in report.findings:
        lines.append(
            f"- {finding.disposition} {finding.rule_id} {finding.subject}: {finding.message}"
        )
        if finding.reason is not None:
            lines.append(f"  Reason: {finding.reason}")
    for issue in report.issues:
        lines.append(f"Issue: {issue}")
    return "\n".join(lines)


def _exit_code(report: PcbGerberX2ReviewReport) -> int:
    if report.status in {"OFF", "PASS"}:
        return 0
    return 2 if report.status == "BLOCKED" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument("--project", required=True, help="Registered PCB project ID")
    parser.add_argument(
        "--export-receipt",
        help="Repository-relative exports.json receipt under the project's ignored build/ output",
    )
    parser.add_argument(
        "--electrical-receipt",
        help="Repository-relative current electrical analysis receipt",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        request = PcbGerberX2ReviewRequest(
            project_id=args.project,
            export_receipt=args.export_receipt,
            electrical_receipt=args.electrical_receipt,
        )
    except ValueError as exc:
        parser.error(str(exc))
    report = inspect_pcb_export_connectivity(args.root.resolve(), request)
    print(report.model_dump_json(indent=2) if args.format == "json" else report_text(report))
    return _exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
