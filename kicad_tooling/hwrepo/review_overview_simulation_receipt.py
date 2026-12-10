"""Source-bound inspection for electrical simulation chart receipts."""

from __future__ import annotations

from pathlib import Path

from .contracts import repo_path
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_artifact_access import read_verified_electrical_model
from .electrical_chart_models import ElectricalChartsReport
from .electrical_report_models import ElectricalAnalysisReport
from .project_source_hashes import compare_source_inventory_freshness
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .review_overview_evidence import ReviewContext, checked_link
from .review_overview_models import OverviewItem, OverviewLink
from .review_overview_receipt_integrity import receipt_artifact_integrity
from .review_overview_result import receipt_result
from .source_state_models import SourceHashComparisonMode, SourceHashInventory


def _chart_requirement_issues(
    context: ReviewContext,
    report: ElectricalChartsReport,
    analysis: ElectricalAnalysisReport,
) -> tuple[str, ...]:
    """Check chart policy modes against the exact requirements bytes they project."""
    projection = report.source_requirements
    if projection is None:
        return ()
    expected = analysis.artifacts_sha256.get("requirements.json")
    if expected is None:
        return ("Source analysis receipt does not bind its requirements file.",)
    path = selected_report_receipt_path(
        context.root, Path(report.source_receipt), "requirements.json"
    )
    try:
        requirements = read_verified_electrical_model(
            path, expected, ElectricalAnalysisContract, name="requirements.json"
        )
        if requirements.sha256 != expected or projection.requirements_sha256 != expected:
            return ("Chart requirement context differs from the source analysis receipt.",)
        contract = requirements.model
    except (OSError, UnicodeError, ValueError):
        return ("Chart requirements are missing, unstable, or invalid.",)
    if contract.project_id != report.project_id:
        return ("Chart requirements identify a different project.",)
    if (
        contract.grounding.mode != projection.grounding_mode
        or contract.power.mode != projection.power_mode
    ):
        return ("Chart requirement modes differ from the source requirements.",)
    return ()


def inspect_simulation_receipt(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, ElectricalChartsReport)
    report = receipt.report
    checksum = receipt.sha256
    if (
        report.project_id != context.project_id
        or not bind_report_receipt_directory(
            context.root, report.run_directory, path.parent
        ).matches
    ):
        raise ValueError("Charts receipt has a different project or output directory")
    stale: list[str] = []
    unknown: list[str] = []
    source_hashes: SourceHashInventory = {}
    commit: str | None = None
    try:
        selected = selected_report_receipt_path(
            context.root, Path(report.source_receipt), "electrical.json"
        )
        if not bind_report_receipt_directory(
            context.root, report.source_receipt, selected.parent
        ).matches:
            raise ValueError("Analysis directory is outside the checkout")
        analysis_receipt = read_report_receipt(selected, ElectricalAnalysisReport)
        analysis = analysis_receipt.report
        analysis_hash = analysis_receipt.sha256
        if (
            analysis.project_id != context.project_id
            or not bind_report_receipt_directory(
                context.root, analysis.run_directory, selected.parent
            ).matches
        ):
            raise ValueError("Analysis receipt identifies a different project or directory")
        if analysis_hash != report.source_report_sha256:
            stale.append("Source analysis receipt changed after chart export.")
        if report.source_requirements is not None:
            stale.extend(_chart_requirement_issues(context, report, analysis))
        if analysis.source is not None:
            commit = analysis.source.commit
            source_hashes = dict(analysis.source.files_sha256)
        if source_hashes:
            freshness = compare_source_inventory_freshness(
                context.root,
                context.source_hashes,
                source_hashes,
                mode=SourceHashComparisonMode.EXPECTED_PATHS,
            )
            if freshness.message is not None:
                stale.append(freshness.message)
        else:
            unknown.append("Analysis has no source-file identity.")
        if analysis.input_sha256:
            freshness = compare_source_inventory_freshness(
                context.root,
                context.source_hashes,
                analysis.input_sha256,
                mode=SourceHashComparisonMode.EXPECTED_PATHS,
            )
            if freshness.message is not None:
                stale.append(freshness.message)
        else:
            unknown.append("Analysis has no input hash inventory.")
        analysis_stale, analysis_unknown = receipt_artifact_integrity(
            context, selected, dict(analysis.artifacts_sha256)
        )
        stale.extend(analysis_stale)
        unknown.extend(analysis_unknown)
    except (OSError, ValueError):
        stale.append("Source analysis receipt is missing or unavailable.")
    chart_stale, chart_unknown = receipt_artifact_integrity(
        context, path, dict(report.artifacts_sha256)
    )
    stale.extend(chart_stale)
    unknown.extend(chart_unknown)
    notes = [f"Source analysis status: {report.source_analysis_status}"]
    if report.source_requirements is not None:
        notes.extend(
            (
                f"Grounding requirement: {report.source_requirements.grounding_mode}",
                f"Power requirement: {report.source_requirements.power_mode}",
            )
        )
    links: list[OverviewLink] = []
    for case in report.cases:
        for name in (case.png, case.svg, case.csv):
            if name is None:
                continue
            expected = report.artifacts_sha256.get(name)
            if expected is None:
                stale.append(f"Chart output has no recorded hash: {name}")
                continue
            link = checked_link(
                context,
                repo_path(path.parent, name),
                f"{case.id}: {Path(name).suffix[1:]}",
                expected,
            )
            if link is not None:
                links.append(link)
    return receipt_result(
        context,
        "simulation",
        path,
        checksum,
        report.status,
        source_hashes=source_hashes,
        source_commit=commit,
        links=tuple(links),
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=tuple(notes),
    )
