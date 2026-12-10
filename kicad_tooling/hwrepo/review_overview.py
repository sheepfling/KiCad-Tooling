"""Build one offline navigation snapshot from explicitly selected project receipts."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from .contracts import write_model
from .evidence import digest
from .project_configuration_sources import capture_project_configuration_by_id
from .project_source_hashes import hash_project_sources as hashes
from .report_receipt_access import selected_report_receipt_path
from .review_overview_evidence import ReviewContext
from .review_overview_freshness import (
    ReviewOverviewFreshnessEvidence,
    SelectedReviewOverviewReceipt,
)
from .review_overview_html import render_review_overview
from .review_overview_models import OverviewItem, OverviewKind, ReviewOverviewReport
from .review_overview_receipts import inspect_receipt
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory

_FILES: tuple[tuple[OverviewKind, str], ...] = (
    ("native", "summary.json"),
    ("findings", "review.json"),
    ("parts", "report.json"),
    ("three_d", "visualization.json"),
    ("simulation", "charts.json"),
    ("verification", "verification.json"),
)


def build_review_overview(
    root: Path,
    project_id: str,
    *,
    native_summary: Path | None = None,
    findings_view: Path | None = None,
    parts_report: Path | None = None,
    three_d_report: Path | None = None,
    charts_report: Path | None = None,
    verification_report: Path | None = None,
    output: Path | None = None,
) -> ReviewOverviewReport:
    """Assess saved receipts without choosing runs or executing engineering tools."""
    root = root.resolve()
    configuration_sources = capture_project_configuration_by_id(root, project_id)
    config = configuration_sources.config
    current = freeze_path_digest_inventory(hashes(root, config.source_roots))
    manifest_hash = configuration_sources.entry.source.sha256
    context = ReviewContext(
        root,
        project_id,
        config,
        current,
        configuration_sources.toolchains_catalog_source,
    )
    selections: tuple[Path | None, ...] = (
        native_summary,
        findings_view,
        parts_report,
        three_d_report,
        charts_report,
        verification_report,
    )
    selected: list[SelectedReviewOverviewReceipt] = []
    items: list[OverviewItem] = []
    for (kind, filename), requested in zip(_FILES, selections, strict=True):
        if requested is None:
            items.append(OverviewItem(kind=kind))
            continue
        path = selected_report_receipt_path(root, requested, filename)
        item = inspect_receipt(context, kind, path)
        selected.append(SelectedReviewOverviewReceipt(kind, path, item))
        items.append(item)
    evidence = ReviewOverviewFreshnessEvidence(
        configuration_sources,
        context,
        tuple(selected),
    )
    evidence.verify()
    target = output or Path("build/review-overview") / f"{project_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt(evidence, project_id, target) as publication:
        report = ReviewOverviewReport(
            project_id=project_id,
            project_manifest=configuration_sources.entry.source.path,
            project_manifest_sha256=manifest_hash,
            toolchain_id=config.toolchain_id,
            kicad_version=config.kicad_version,
            toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
            current_source_hashes=current,
            items=tuple(items),
            output_directory=str(publication.output_directory),
        )
        html_path = publication.staging_directory / "index.html"
        html_path.write_text(render_review_overview(root, report), encoding="utf-8")
        evidence.verify()
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory({"index.html": digest(html_path)})
            }
        )
        write_model(publication.staging_directory / "overview.json", report)
    return report
