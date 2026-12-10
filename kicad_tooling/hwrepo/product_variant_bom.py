"""Compare two authored product variants using the canonical BOM projection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from uuid import uuid4

from .comparison_change import change_state
from .contracts import repo_path, write_model
from .evidence import digest
from .generation import bom_rows
from .model_primitives import Digest
from .part_catalog_models import PartRevisionIndex
from .product import load_repository
from .product_models import AssemblyKind, BomRow, ProductInstancePath, ProductRecord
from .product_occurrences import product_occurrence_index
from .product_source_inputs import (
    capture_product_source,
    read_product_source,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from .product_variant_bom_html import render_product_variant_bom
from .product_variant_bom_models import (
    ProductVariantBomReport,
    VariantBomInstanceDifference,
    VariantBomInstanceIndex,
    VariantBomInstanceState,
    VariantBomPartDifference,
)
from .product_visual import build_product_visual
from .product_visual_html import render_product_visual
from .product_visual_models import ProductVisualReport
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import PathDigestInventory, freeze_path_digest_inventory


def instance_states(
    view: ProductVisualReport,
    product: ProductRecord,
    revisions: PartRevisionIndex | None,
) -> VariantBomInstanceIndex:
    assemblies = {item.id: item for item in product.assemblies}
    result: dict[ProductInstancePath, VariantBomInstanceState] = {}
    for instance in view.instances:
        if instance.kind not in {"PART", "PURCHASED", "UNRESOLVED"}:
            continue
        assembly = assemblies.get(instance.item)
        identifier = (
            assembly.purchase_part
            if assembly is not None and assembly.kind is AssemblyKind.PURCHASED
            else instance.item
        )
        if revisions is None or identifier is None:
            part_id = None
            revision = None
        else:
            revision = revisions.get(identifier)
            part_id = identifier if revision is not None else None
        result[instance.path] = VariantBomInstanceState(
            item=instance.item,
            part_id=part_id,
            revision=revision,
            quantity=instance.quantity,
            population=(
                instance.population if revisions is None or revision is not None else "UNRESOLVED"
            ),
        )
    return MappingProxyType(result)


def part_differences(
    before: tuple[BomRow, ...], after: tuple[BomRow, ...]
) -> tuple[VariantBomPartDifference, ...]:
    old = {(item.part_id, item.revision): item for item in before}
    new = {(item.part_id, item.revision): item for item in after}
    if len(old) != len(before) or len(new) != len(after):
        raise ValueError("Canonical BOM repeats a part and revision")
    return tuple(
        VariantBomPartDifference(
            part_id=part_id,
            revision=revision,
            change=change_state(old.get((part_id, revision)), new.get((part_id, revision))),
            before=old.get((part_id, revision)),
            after=new.get((part_id, revision)),
        )
        for part_id, revision in sorted(old.keys() | new.keys())
    )


@dataclass(frozen=True, slots=True)
class ProductVariantBomViewEvidence:
    """Bind one selected product visual report to its staged receipt bytes."""

    report: ProductVisualReport
    staging_directory: Path
    receipt_sha256: Digest


@dataclass(frozen=True, slots=True)
class ProductVariantBomFreshnessEvidence:
    """Retain and recheck both selected reports, their artifacts, and live sources."""

    root: Path
    source_hashes: PathDigestInventory
    before: ProductVariantBomViewEvidence
    after: ProductVariantBomViewEvidence

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))

    def verify(self) -> None:
        """Reject changed nested receipts, artifacts, or authored product sources."""
        for view in (self.before, self.after):
            if digest(view.staging_directory / "product-visual.json") != view.receipt_sha256:
                raise ValueError("Selected product visual receipt changed during comparison")
            for name, expected in view.report.artifacts_sha256.items():
                if digest(view.staging_directory / name) != expected:
                    raise ValueError(f"Variant view artifact changed: {name}")
        if any(
            digest(repo_path(self.root, name)) != expected
            for name, expected in self.source_hashes.items()
        ):
            raise ValueError("Product source changed during variant comparison")


def _capture_variant_view(
    root: Path,
    product_id: str,
    variant_id: str,
    name: str,
    publication: StagedReceiptDirectory,
) -> ProductVariantBomViewEvidence:
    staging_directory = publication.staging_directory / name
    report = build_product_visual(root, product_id, variant_id, staging_directory)
    report = report.model_copy(
        update={"output_directory": str(publication.output_directory / name)}
    )
    (staging_directory / "index.html").write_text(
        render_product_visual(report, root), encoding="utf-8"
    )
    report = report.model_copy(
        update={
            "artifacts_sha256": freeze_path_digest_inventory(
                {
                    artifact: digest(staging_directory / artifact)
                    for artifact in report.artifacts_sha256
                }
            )
        }
    )
    receipt = staging_directory / "product-visual.json"
    write_model(receipt, report)
    return ProductVariantBomViewEvidence(
        report=report,
        staging_directory=staging_directory,
        receipt_sha256=digest(receipt),
    )


def _capture_variant_views(
    root: Path,
    product_id: str,
    before_variant: str,
    after_variant: str,
    publication: StagedReceiptDirectory,
) -> ProductVariantBomFreshnessEvidence:
    before = _capture_variant_view(root, product_id, before_variant, "before", publication)
    after = _capture_variant_view(root, product_id, after_variant, "after", publication)
    if (
        before.report.source_hashes != after.report.source_hashes
        or before.report.product_sha256 != after.report.product_sha256
    ):
        raise ValueError("Selected variants must have the same product source revision")
    return ProductVariantBomFreshnessEvidence(
        root=root,
        source_hashes=before.report.source_hashes,
        before=before,
        after=after,
    )


def compare_product_variants(
    root: Path,
    product_id: str,
    before_variant: str,
    after_variant: str,
    output: Path | None = None,
) -> ProductVariantBomReport:
    """Retain two explicit variant views and compare their authored BOM rows."""
    if before_variant == after_variant:
        raise ValueError("Select two distinct product variants")
    root = root.resolve()
    target = output or Path("build/product-variant-bom") / f"{product_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt_from_factory(
        root,
        product_id,
        target,
        lambda publication: _capture_variant_views(
            root, product_id, before_variant, after_variant, publication
        ),
    ) as (publication, freshness):
        before = freshness.before.report
        after = freshness.after.report
        product_capture = capture_product_source(
            freshness.before.staging_directory / "product.json", before.product_path
        )
        product_source = product_capture.source
        if product_source.sha256 != before.product_sha256:
            raise ValueError("Retained product record changed during comparison")
        product = product_source.record
        occurrence_index = product_occurrence_index(product_source)
        variants = {item.id: item for item in product.variants}
        repository = load_repository(root, ())
        revisions: PartRevisionIndex = MappingProxyType(
            {name: part.revision for name, part in repository.parts.items()}
        )
        old_instances = instance_states(before, product, revisions)
        new_instances = instance_states(after, product, revisions)
        if old_instances.keys() != new_instances.keys():
            raise ValueError("Variant instance scope changed during comparison")
        instances = tuple(
            VariantBomInstanceDifference(
                path=path,
                change=change_state(old_instances[path], new_instances[path]),
                before=old_instances[path],
                after=new_instances[path],
            )
            for path in sorted(old_instances)
        )
        issues = list(dict.fromkeys((*before.issues, *after.issues)))
        issues.extend(
            f"{item.code} at {item.location}: {item.message}" for item in repository.issues
        )
        projected = before.status == after.status == "CURRENT" and not issues
        parts: tuple[VariantBomPartDifference, ...] = ()
        if projected:
            try:
                parts = part_differences(
                    bom_rows(
                        product,
                        repository.parts,
                        variants[before_variant],
                        occurrence_index=occurrence_index,
                    ),
                    bom_rows(
                        product,
                        repository.parts,
                        variants[after_variant],
                        occurrence_index=occurrence_index,
                    ),
                )
            except (KeyError, ValueError) as exc:
                projected = False
                issues.append(f"Canonical BOM projection unavailable: {exc}")
        freshness.verify()
        directory = publication.output_directory
        report = ProductVariantBomReport(
            product_id=product_id,
            product_revision=product.revision,
            before_variant=before_variant,
            before_variant_revision=variants[before_variant].revision,
            after_variant=after_variant,
            after_variant_revision=variants[after_variant].revision,
            product_path=before.product_path,
            product_sha256=before.product_sha256,
            source_hashes=before.source_hashes,
            before_view_sha256=freshness.before.receipt_sha256,
            after_view_sha256=freshness.after.receipt_sha256,
            status="CURRENT" if projected else "REVIEW",
            bom_projection=projected,
            issues=tuple(issues),
            instances=instances,
            parts=parts,
            output_directory=str(directory),
        )
        staging_directory = publication.staging_directory
        (staging_directory / "index.html").write_text(
            render_product_variant_bom(report), encoding="utf-8"
        )
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {
                        "index.html": digest(staging_directory / "index.html"),
                        "before/product-visual.json": report.before_view_sha256,
                        "after/product-visual.json": report.after_view_sha256,
                    }
                )
            }
        )
        write_model(staging_directory / "comparison.json", report)
    return report
