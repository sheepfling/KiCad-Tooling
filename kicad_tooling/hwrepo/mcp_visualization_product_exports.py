"""Register product and BOM visualization tools."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .board_variant_compare import compare_board_variants as compare_native_board_variants
from .board_variant_compare_models import BoardVariantComparisonReport
from .bom_compare import compare_bom
from .bom_compare_models import BomComparisonReport
from .cross_probe import build_cross_probe_request
from .cross_probe_models import CrossProbeReport
from .cross_probe_operation_models import CrossProbeBuildRequest
from .mcp_server_guardrails import service_operation
from .mcp_workflow_paths import fresh_output
from .product_revision_bom import compare_product_revisions
from .product_revision_bom_models import ProductRevisionBomReport
from .product_variant_bom import compare_product_variants
from .product_variant_bom_models import ProductVariantBomReport
from .product_visual import build_product_visual
from .product_visual_models import ProductVisualReport
from .variant_parts_review import build_variant_parts_review
from .variant_parts_review_models import VariantPartsReviewReport


def register_product_visualization_exports(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Register product and BOM visualization tools."""

    def export_product_visual(
        product_id: str,
        variant_id: str,
        view_id: str,
        electrical_receipts: Mapping[str, str] | None = None,
    ) -> ProductVisualReport:
        """Explore one variant and optional explicit per-project electrical receipts."""
        with service_operation(operation):
            return build_product_visual(
                root,
                product_id,
                variant_id,
                fresh_output(root, "product-visual", view_id),
                electrical_receipts=(
                    None
                    if electrical_receipts is None
                    else {
                        project_id: Path(receipt)
                        for project_id, receipt in electrical_receipts.items()
                    }
                ),
            )

    server.tool(annotations=create_only)(export_product_visual)

    def compare_product_variant_bom(
        product_id: str, before_variant: str, after_variant: str, view_id: str
    ) -> ProductVariantBomReport:
        """Compare two authored variants using the canonical product BOM projection."""
        with service_operation(operation):
            return compare_product_variants(
                root,
                product_id,
                before_variant,
                after_variant,
                fresh_output(root, "product-variant-bom", view_id),
            )

    server.tool(annotations=create_only)(compare_product_variant_bom)

    def compare_product_revision_bom(
        baseline: str, candidate: str, view_id: str
    ) -> ProductRevisionBomReport:
        """Compare two explicitly saved product views across source revisions."""
        with service_operation(operation):
            return compare_product_revisions(
                root,
                Path(baseline),
                Path(candidate),
                fresh_output(root, "product-revision-bom", view_id),
            )

    server.tool(annotations=create_only)(compare_product_revision_bom)

    def compare_parts_bom(
        project_id: str, view_id: str, before: str, after: str
    ) -> BomComparisonReport:
        """Compare two explicit saved parts plans in a fresh offline review."""
        with service_operation(operation):
            return compare_bom(
                root,
                project_id,
                Path(before),
                Path(after),
                fresh_output(root, "bom-comparison", view_id),
            )

    server.tool(annotations=create_only)(compare_parts_bom)

    def compare_board_variants(
        project_id: str,
        view_id: str,
        findings_view: str,
        before_variant: str,
        after_variant: str,
    ) -> BoardVariantComparisonReport:
        """Compare two retained named schematic and PCB populations."""
        with service_operation(operation):
            return compare_native_board_variants(
                root,
                project_id,
                Path(findings_view),
                before_variant,
                after_variant,
                fresh_output(root, "board-variant-comparison", view_id),
            )

    server.tool(annotations=create_only)(compare_board_variants)

    def export_bom_cross_probe(
        project_id: str,
        view_id: str,
        parts_report: str,
        findings_view: str,
        assembly_variant: str | None = None,
    ) -> CrossProbeReport:
        """Locate fitted BOM references on verified saved design drawings."""
        with service_operation(operation):
            return build_cross_probe_request(
                root,
                CrossProbeBuildRequest(
                    project_id=project_id,
                    parts_report=Path(parts_report),
                    findings_view=Path(findings_view),
                    output=fresh_output(root, "cross-probe", view_id),
                    assembly_variant=assembly_variant,
                ),
            )

    server.tool(annotations=create_only)(export_bom_cross_probe)

    def export_variant_parts_review(
        project_id: str,
        view_id: str,
        parts_report: str,
        findings_view: str,
        assembly_variant: str,
    ) -> VariantPartsReviewReport:
        """Reconcile one native board variant into a review BOM and drawing navigation."""
        with service_operation(operation):
            return build_variant_parts_review(
                root,
                project_id,
                Path(parts_report),
                Path(findings_view),
                assembly_variant,
                fresh_output(root, "variant-parts", view_id),
            )

    server.tool(annotations=create_only)(export_variant_parts_review)
