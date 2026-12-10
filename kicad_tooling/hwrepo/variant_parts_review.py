"""Build a named-variant BOM from verified schematic and PCB exports."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .artifact_access import artifact_file, read_regular_bytes
from .contracts import parse_model_text, read_model, repo_path
from .cross_probe_variant import read_variant_observation
from .evidence import digest
from .findings_view_models import FindingsViewReport
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_summary_binding
from .part_catalog_models import PartsCatalog
from .parts_receipts import read_parts_receipt
from .project_configuration_sources import capture_project_configuration_by_id
from .project_source_hashes import (
    compare_source_inventory_freshness,
)
from .project_source_hashes import (
    hash_project_sources as hashes,
)
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .source_state_models import SourceHashComparisonMode, SourceHashInventory
from .variant_parts_population import prepare_variant_purchasing_plan
from .variant_parts_review_evidence import (
    VariantPartsReviewInputs,
    publish_variant_parts_review,
)
from .variant_parts_review_models import VariantPartsReviewReport


def build_variant_parts_review(
    root: Path,
    project_id: str,
    parts_report: Path,
    findings_view: Path,
    assembly_variant: str,
    output: Path | None = None,
) -> VariantPartsReviewReport:
    """Prepare review quantities only where one native variant reconciles."""
    root = root.resolve()
    configuration = capture_project_configuration_by_id(root, project_id)
    project = configuration.project
    config = configuration.config
    current: SourceHashInventory = hashes(root, config.source_roots)
    parts_receipt = read_parts_receipt(root, parts_report, project_id)
    parts = parts_receipt.report
    if parts.plan is None:
        raise ValueError("Parts receipt has no BOM plan")
    if configuration.registry.registry.catalogs.parts not in parts.input_hashes:
        raise ValueError("Parts receipt lacks source-bound parts catalog; prepare parts again")

    findings_path = selected_report_receipt_path(root, findings_view, "review.json")
    findings_receipt = read_report_receipt(findings_path, FindingsViewReport)
    findings = findings_receipt.report
    if (
        dict(parts.source_hashes) != current
        or findings.project_id != project_id
        or dict(findings.source_hashes) != current
        or not bind_report_receipt_directory(
            root, findings.output_directory, findings_path.parent
        ).matches
    ):
        raise ValueError("Parts and findings receipts must match the current project source")
    freshness = compare_source_inventory_freshness(
        root,
        current,
        parts.input_hashes,
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )
    if freshness.message is not None:
        raise ValueError(f"Parts catalog or preferences are stale: {freshness.message}")

    summary_path = artifact_file(root, findings.native_summary)
    summary_bytes, _ = read_regular_bytes(summary_path, maximum=8 * 1024 * 1024)
    summary_sha256 = hashlib.sha256(summary_bytes).hexdigest()
    if summary_sha256 != findings.native_summary_sha256:
        raise ValueError("Findings native summary changed")
    summary = parse_model_text(summary_bytes.decode("utf-8"), ValidationSummary)
    validate_native_summary_binding(
        summary,
        config,
        current,
        configuration.toolchains_catalog_source,
    )
    observation = read_variant_observation(
        root,
        config,
        current,
        findings,
        assembly_variant,
        summary.artifacts_sha256.get("netlist.xml"),
    )
    catalog_path = repo_path(root, configuration.registry.registry.catalogs.parts)
    catalog_sha256 = digest(catalog_path)
    catalog = read_model(catalog_path, PartsCatalog)
    purchase_plan, unresolved = prepare_variant_purchasing_plan(
        observation,
        catalog,
        parts.plan.preferences,
        project.component_identity.part_ids,
    )
    inputs = VariantPartsReviewInputs(
        root=root,
        project_id=project_id,
        configuration=configuration,
        source_hashes=current,
        parts_receipt=parts_receipt,
        findings_receipt=findings_receipt,
        summary_path=summary_path,
        summary_sha256=summary_sha256,
        summary=summary,
        catalog_path=catalog_path,
        catalog_sha256=catalog_sha256,
        catalog=catalog,
        observation=observation,
        purchase_plan=purchase_plan,
        unresolved=unresolved,
    )
    inputs.verify()
    return publish_variant_parts_review(inputs, output)
