"""Register review, measurement, and evidence comparison tools."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from threading import Lock
from typing import Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .electrical_ac_comparison import compare_ac_runs
from .electrical_chart_models import AcComparisonReport
from .import_review import build_import_review
from .import_review_models import ImportReviewReport
from .mcp_server_guardrails import import_path, service_operation
from .mcp_workflow_paths import fresh_output
from .measured_comparison import compare_measured_series
from .measured_comparison_models import MeasuredComparisonReport
from .measured_series import import_measured_series
from .measured_series_models import MeasuredSeriesReport
from .physical_voltage import build_physical_voltage_review
from .physical_voltage_models import PhysicalVoltageReviewReport
from .release_readiness_view import capture_release_readiness
from .release_readiness_view_models import ReleaseReadinessViewReport
from .review_handoff import export_review_handoff
from .review_handoff_models import ReviewHandoffReport
from .supplier_analysis import compare_supplier_snapshots
from .supplier_analysis_models import SupplierAnalysisReport
from .verification_history import compare_verification_history
from .verification_history_models import VerificationHistoryReport


def register_evidence_visualization_exports(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Register review, measurement, and evidence comparison tools."""

    def compare_electrical_ac_runs(
        project_id: str,
        baseline: str,
        candidate: str,
        case_id: str,
        measure_id: str,
        view_id: str,
    ) -> AcComparisonReport:
        """Overlay one matching AC measurement from two saved analysis receipts."""
        with service_operation(operation):
            return compare_ac_runs(
                root,
                project_id,
                Path(baseline),
                Path(candidate),
                case_id,
                measure_id,
                fresh_output(root, "electrical-ac-comparison", view_id),
            )

    server.tool(annotations=create_only)(compare_electrical_ac_runs)

    def export_verification_history(
        project_id: str,
        view_id: str,
        baseline: str,
        candidate: str,
        baseline_release: str | None = None,
        candidate_release: str | None = None,
        baseline_readiness: str | None = None,
        candidate_readiness: str | None = None,
    ) -> VerificationHistoryReport:
        """Compare two explicit saved overviews without rerunning checks or granting approval."""
        with service_operation(operation):
            return compare_verification_history(
                root,
                project_id,
                Path(baseline),
                Path(candidate),
                baseline_release=None if baseline_release is None else Path(baseline_release),
                candidate_release=None if candidate_release is None else Path(candidate_release),
                baseline_readiness=None if baseline_readiness is None else Path(baseline_readiness),
                candidate_readiness=None
                if candidate_readiness is None
                else Path(candidate_readiness),
                output=fresh_output(root, "verification-history", view_id),
            )

    server.tool(annotations=create_only)(export_verification_history)

    def export_release_readiness_view(manifest: str, view_id: str) -> ReleaseReadinessViewReport:
        """Save a source-linked result of one read-only release check."""
        with service_operation(operation):
            return capture_release_readiness(
                root, Path(manifest), fresh_output(root, "release-readiness-view", view_id)
            )

    server.tool(annotations=create_only)(export_release_readiness_view)

    def export_review_handoff_packet(
        project_id: str,
        view_id: str,
        baseline: str,
        candidate: str,
        notes: str,
        fingerprints: Sequence[str],
    ) -> ReviewHandoffReport:
        """Retain selected historical findings and attributed project-owned notes."""
        with service_operation(operation):
            return export_review_handoff(
                root,
                project_id,
                Path(baseline),
                Path(candidate),
                Path(notes),
                tuple(fingerprints),
                fresh_output(root, "review-handoff", view_id),
            )

    server.tool(annotations=create_only)(export_review_handoff_packet)

    def compare_supplier_offers(
        project_id: str,
        view_id: str,
        parts_receipt: str,
        before: str,
        after: str,
        as_of: str,
        max_age_days: int,
    ) -> SupplierAnalysisReport:
        """Compare two dated, manually captured supplier snapshots for one saved BOM."""
        with service_operation(operation):
            return compare_supplier_snapshots(
                root,
                project_id,
                Path(parts_receipt),
                Path(before),
                Path(after),
                date.fromisoformat(as_of),
                max_age_days,
                fresh_output(root, "supplier-analysis", view_id),
            )

    server.tool(annotations=create_only)(compare_supplier_offers)

    def export_import_review(
        source: str, project_id: str, toolchain_id: str, view_id: str
    ) -> ImportReviewReport:
        """Show one permitted import's files, dependencies, toolchain and repair actions."""
        with service_operation(operation):
            path = import_path(root, source, permitted_sources, require_project=False)
            return build_import_review(
                root,
                path,
                project_id,
                toolchain_id,
                fresh_output(root, "import-review", view_id),
            )

    server.tool(annotations=create_only)(export_import_review)

    def import_measured_time_series(
        project_id: str,
        view_id: str,
        source: str,
        time_column: str,
        time_unit: Literal["s", "ms", "us", "ns", "iso8601"],
        channels: Sequence[str],
    ) -> MeasuredSeriesReport:
        """Import project-owned CSV with explicit time and channel=unit mappings."""
        with service_operation(operation):
            return import_measured_series(
                root,
                project_id,
                Path(source),
                time_column,
                time_unit,
                tuple(channels),
                fresh_output(root, "measured-series", view_id),
            )

    server.tool(annotations=create_only)(import_measured_time_series)

    def compare_measured_runs(
        project_id: str,
        view_id: str,
        baseline: str,
        candidate: str,
        channel: str,
        alignment: Literal["absolute", "elapsed"],
        baseline_capture: str | None = None,
        candidate_capture: str | None = None,
        requirement: str | None = None,
        interpolation: Literal["linear"] | None = None,
        max_gap_s: Decimal | None = None,
    ) -> MeasuredComparisonReport:
        """Overlay retained measurements and optionally review a shared voltage envelope."""
        with service_operation(operation):
            return compare_measured_series(
                root,
                project_id,
                Path(baseline),
                Path(candidate),
                channel,
                alignment,
                fresh_output(root, "measured-comparison", view_id),
                baseline_capture=None if baseline_capture is None else Path(baseline_capture),
                candidate_capture=None if candidate_capture is None else Path(candidate_capture),
                requirement=None if requirement is None else Path(requirement),
                interpolation=interpolation,
                max_gap_s=max_gap_s,
            )

    server.tool(annotations=create_only)(compare_measured_runs)

    def export_physical_voltage_review(
        project_id: str,
        view_id: str,
        measured_receipt: str,
        capture: str,
        requirement: str | None = None,
    ) -> PhysicalVoltageReviewReport:
        """Compare one saved voltage channel with exact project-authored conditions and limits."""
        with service_operation(operation):
            return build_physical_voltage_review(
                root,
                project_id,
                Path(measured_receipt),
                Path(capture),
                None if requirement is None else Path(requirement),
                fresh_output(root, "physical-voltage", view_id),
            )

    server.tool(annotations=create_only)(export_physical_voltage_review)
