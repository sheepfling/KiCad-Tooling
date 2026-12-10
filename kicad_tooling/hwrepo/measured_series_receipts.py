"""Shared validation for explicitly selected measured-series receipts."""

from __future__ import annotations

from pathlib import Path

from .contracts import repo_path
from .evidence import digest
from .measured_series_models import MeasuredSeriesReport
from .report_receipt_access import (
    LoadedReportReceipt,
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)

RETAINED_MEASUREMENT_ARTIFACTS = ("source.csv", "data.csv", "plot.svg", "plot.png")


def read_measured_receipt(
    root: Path, project_id: str, selected: Path
) -> LoadedReportReceipt[MeasuredSeriesReport]:
    path = selected_report_receipt_path(root, selected, "measured-series.json")
    receipt = read_report_receipt(path, MeasuredSeriesReport)
    report = receipt.report
    if (
        report.project_id != project_id
        or not bind_report_receipt_directory(root, report.output_directory, path.parent).matches
    ):
        raise ValueError("Measured receipt identifies a different project or output directory")
    return receipt


def measured_artifact_issues(path: Path, report: MeasuredSeriesReport) -> tuple[str, ...]:
    issues: list[str] = []
    for name in RETAINED_MEASUREMENT_ARTIFACTS:
        expected = report.artifacts_sha256.get(name)
        try:
            selected = repo_path(path.parent, name)
            current = digest(selected) if selected.is_file() else None
        except (OSError, ValueError):
            current = None
        if expected is None or current != expected:
            issues.append(f"Retained measurement artifact is missing or changed: {name}")
    if report.artifacts_sha256.get("source.csv") != report.source_sha256:
        issues.append("Retained source CSV hash differs from the measured receipt source hash.")
    return tuple(issues)
