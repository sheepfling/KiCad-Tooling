"""Build a source-bound timeline from explicit saved supplier snapshots."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from uuid import uuid4

from .artifact_access import read_regular_bytes
from .contracts import write_model
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import (
    SourceInventoryFreshnessRecord,
    freeze_path_digest_inventory,
)
from .sourcing_models import SourcingSnapshot
from .supplier_analysis_inputs import (
    SupplierAnalysisInputs,
    SupplierInputsFreshnessEvidence,
    load_supplier_inputs,
)
from .supplier_analysis_models import SupplierOfferCost
from .supplier_offer_calculations import (
    SupplierPartQuantitySummary,
    cost_supplier_offer,
    parts_quantities,
    snapshot_record,
)
from .supplier_timeline_html import render_supplier_timeline
from .supplier_timeline_models import (
    SupplierOfferSeries,
    SupplierTimelinePoint,
    SupplierTimelinePointSelection,
    SupplierTimelineReport,
)

_MIN_POINTS = 3
_MAX_POINTS = 32
_SeriesKey = tuple[str, str, str, int, str]


def _costs_by_series(
    snapshot: SourcingSnapshot,
    part_quantities: SupplierPartQuantitySummary,
) -> dict[_SeriesKey, SupplierOfferCost]:
    result: dict[_SeriesKey, SupplierOfferCost] = {}
    for offer in snapshot.offers:
        key = (
            offer.part_id,
            offer.supplier,
            offer.supplier_sku,
            offer.quantity_break,
            offer.currency,
        )
        if key in result:
            raise ValueError(f"Sourcing snapshot repeats supplier/SKU/break/currency for {key}")
        result[key] = cost_supplier_offer(offer, part_quantities)
    return result


def _series(
    snapshots: Sequence[SourcingSnapshot],
    part_quantities: SupplierPartQuantitySummary,
) -> tuple[SupplierOfferSeries, ...]:
    keyed: tuple[dict[_SeriesKey, SupplierOfferCost], ...] = tuple(
        _costs_by_series(item, part_quantities) for item in snapshots
    )
    all_keys: set[_SeriesKey] = set()
    for item in keyed:
        all_keys.update(item)
    keys = sorted(all_keys)
    return tuple(
        SupplierOfferSeries(
            part_id=key[0],
            supplier=key[1],
            supplier_sku=key[2],
            quantity_break=key[3],
            currency=key[4],
            observations=tuple(item.get(key) for item in keyed),
        )
        for key in keys
    )


def _issues(
    inputs: SupplierAnalysisInputs,
    points: Sequence[SupplierTimelinePoint],
    part_quantities: SupplierPartQuantitySummary,
) -> tuple[str, ...]:
    issues: list[str] = []
    source_message = inputs.source_freshness.message
    if source_message is not None:
        issues.append(
            f"Parts source is {inputs.source_freshness.status.value.lower()}: {source_message}"
        )
    for point in points:
        if point.snapshot.freshness != "CURRENT":
            issues.append(
                f"{point.label} offers are {point.snapshot.freshness.lower()} on the selected as-of date."
            )
        if point.snapshot.validation_status != "PASS":
            issues.append(f"{point.label} snapshot fails local catalog/identity validation.")
    if part_quantities.ambiguous_part_ids:
        issues.append(
            "Part identities have multiple BOM revisions: "
            f"{', '.join(sorted(part_quantities.ambiguous_part_ids))}."
        )
    if part_quantities.unresolved_references:
        issues.append(
            "Fitted references lack a resolved BOM line: "
            f"{', '.join(part_quantities.unresolved_references)}."
        )
    return tuple(issues)


def _validate_points(
    points: Sequence[SupplierTimelinePointSelection],
) -> tuple[SupplierTimelinePointSelection, ...]:
    selected = tuple(points)
    if not _MIN_POINTS <= len(selected) <= _MAX_POINTS:
        raise ValueError(f"Select between {_MIN_POINTS} and {_MAX_POINTS} supplier timeline points")
    labels = tuple(item.label for item in selected)
    if len(set(labels)) != len(labels):
        raise ValueError("Supplier timeline point labels must be unique")
    return selected


def _retain_inputs(directory: Path, inputs: SupplierAnalysisInputs) -> dict[RepositoryPath, Digest]:
    retained: list[tuple[RepositoryPath, Path, Digest]] = [
        ("parts-report.json", inputs.parts_path, inputs.parts_sha256)
    ]
    retained.extend(
        (f"snapshot-{index:02d}.json", item.path, item.sha256)
        for index, item in enumerate(inputs.snapshots, 1)
    )
    hashes: dict[RepositoryPath, Digest] = {}
    for name, path, expected in retained:
        raw, _ = read_regular_bytes(path, maximum=16 * 1024 * 1024)
        checksum = hashlib.sha256(raw).hexdigest()
        if checksum != expected:
            raise ValueError(f"Selected evidence changed during copy: {name}")
        (directory / name).write_bytes(raw)
        hashes[name] = checksum
    return hashes


def build_supplier_timeline(
    root: Path,
    project_id: str,
    parts_receipt: Path,
    points: Sequence[SupplierTimelinePointSelection],
    as_of: date,
    max_age_days: int,
    output: Path | None = None,
) -> SupplierTimelineReport:
    """Render ordered historical supplier observations without live sourcing."""
    root = root.resolve()
    selected = _validate_points(points)
    if max_age_days < 0:
        raise ValueError("Maximum offer age must be non-negative")
    inputs = load_supplier_inputs(
        root,
        project_id,
        parts_receipt,
        tuple(Path(item.snapshot) for item in selected),
    )
    if inputs.parts.plan is None:
        raise ValueError("Selected parts receipt has no BOM plan")
    part_quantities = parts_quantities(inputs.parts.plan)
    snapshots = tuple(item.snapshot for item in inputs.snapshots)
    report_points = tuple(
        SupplierTimelinePoint(
            label=selection.label,
            snapshot=snapshot_record(
                root, item.path, item.snapshot, item.sha256, as_of, max_age_days
            ),
        )
        for selection, item in zip(selected, inputs.snapshots, strict=True)
    )
    offer_series = _series(snapshots, part_quantities)
    currencies = tuple(sorted({item.currency for item in offer_series}))
    issues = list(_issues(inputs, report_points, part_quantities))
    if len(currencies) > 1:
        issues.append(
            "Offers use multiple currencies; histories remain in separate currency scopes."
        )

    freshness = SupplierInputsFreshnessEvidence(
        root=root,
        project_id=project_id,
        parts_receipt=parts_receipt,
        snapshot_paths=tuple(Path(item.snapshot) for item in selected),
        captured_inputs=inputs,
    )
    freshness.verify()
    target = output or Path("build/supplier-timeline") / f"{project_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt(freshness, project_id, target) as publication:
        directory = publication.staging_directory
        hashes = _retain_inputs(directory, inputs)
        report = SupplierTimelineReport(
            project_id=project_id,
            parts_receipt=inputs.parts_path.relative_to(root).as_posix(),
            parts_receipt_sha256=inputs.parts_sha256,
            parts_source_hashes=inputs.parts.source_hashes,
            parts_input_hashes=inputs.parts.input_hashes,
            parts_source_current=inputs.source_freshness.is_current,
            parts_source_freshness=SourceInventoryFreshnessRecord.from_result(
                inputs.source_freshness
            ),
            parts_source_comparison_basis=inputs.source_comparison_basis,
            as_of=as_of,
            max_age_days=max_age_days,
            points=report_points,
            series=offer_series,
            unresolved_references=part_quantities.unresolved_references,
            currencies=currencies,
            issues=tuple(issues),
            output_directory=str(publication.output_directory),
        )
        (directory / "index.html").write_text(
            render_supplier_timeline(report),
            encoding="utf-8",
        )
        hashes["index.html"] = digest(directory / "index.html")
        report = report.model_copy(
            update={"artifacts_sha256": freeze_path_digest_inventory(hashes)}
        )
        write_model(directory / "supplier-timeline.json", report)
    return report
