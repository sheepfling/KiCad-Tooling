"""Compare two manually captured supplier snapshots against one saved BOM."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from uuid import uuid4

from .artifact_access import read_regular_bytes
from .contracts import write_model
from .evidence import digest
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import SourceInventoryFreshnessRecord, freeze_path_digest_inventory
from .sourcing_models import SourcingSnapshot
from .supplier_analysis_html import render_supplier_analysis
from .supplier_analysis_inputs import (
    SupplierInputsFreshnessEvidence,
    load_supplier_inputs,
)
from .supplier_analysis_models import (
    SupplierAnalysisReport,
    SupplierOfferCost,
    SupplierOfferDifference,
)
from .supplier_offer_calculations import (
    SupplierPartQuantitySummary,
    cost_supplier_offer,
    parts_quantities,
    snapshot_record,
)


def _offers(
    before: SourcingSnapshot,
    after: SourcingSnapshot,
    part_quantities: SupplierPartQuantitySummary,
) -> tuple[SupplierOfferDifference, ...]:
    def keyed(snapshot: SourcingSnapshot) -> dict[tuple[str, str, str, int], SupplierOfferCost]:
        result: dict[tuple[str, str, str, int], SupplierOfferCost] = {}
        for offer in snapshot.offers:
            key = (offer.part_id, offer.supplier, offer.supplier_sku, offer.quantity_break)
            if key in result:
                raise ValueError(f"Sourcing snapshot repeats supplier/SKU/break for {key}")
            result[key] = cost_supplier_offer(offer, part_quantities)
        return result

    old, new = keyed(before), keyed(after)
    result: list[SupplierOfferDifference] = []
    for key in sorted(old.keys() | new.keys()):
        left, right = old.get(key), new.get(key)
        change = (
            "NOT_RECORDED_BEFORE"
            if left is None
            else "NOT_RECORDED_AFTER"
            if right is None
            else "UNCHANGED"
            if left == right
            else "CHANGED"
        )
        result.append(
            SupplierOfferDifference(
                part_id=key[0],
                supplier=key[1],
                supplier_sku=key[2],
                quantity_break=key[3],
                change=change,
                before=left,
                after=right,
            )
        )
    return tuple(result)


def compare_supplier_snapshots(
    root: Path,
    project_id: str,
    parts_receipt: Path,
    before: Path,
    after: Path,
    as_of: date,
    max_age_days: int,
    output: Path | None = None,
) -> SupplierAnalysisReport:
    """Review dated offers with explicit packaging and without currency conversion."""
    root = root.resolve()
    if max_age_days < 0:
        raise ValueError("Maximum offer age must be non-negative")
    inputs = load_supplier_inputs(root, project_id, parts_receipt, (before, after))
    if inputs.parts.plan is None:
        raise ValueError("Selected parts receipt has no BOM plan")
    old_input, new_input = inputs.snapshots
    part_quantities = parts_quantities(inputs.parts.plan)
    differences = _offers(old_input.snapshot, new_input.snapshot, part_quantities)
    old = snapshot_record(
        root,
        old_input.path,
        old_input.snapshot,
        old_input.sha256,
        as_of,
        max_age_days,
    )
    new = snapshot_record(
        root,
        new_input.path,
        new_input.snapshot,
        new_input.sha256,
        as_of,
        max_age_days,
    )
    currencies = tuple(
        sorted(
            {
                offer.currency
                for item in differences
                for offer in (item.before, item.after)
                if offer is not None
            }
        )
    )
    issues: list[str] = []
    source_message = inputs.source_freshness.message
    if source_message is not None:
        issues.append(
            f"Parts source is {inputs.source_freshness.status.value.lower()}: {source_message}"
        )
    for label, snapshot in (("Before", old), ("After", new)):
        if snapshot.freshness != "CURRENT":
            issues.append(
                f"{label} offers are {snapshot.freshness.lower()} on the selected as-of date."
            )
        if snapshot.validation_status != "PASS":
            issues.append(f"{label} snapshot fails local catalog/identity validation.")
    if len(currencies) > 1:
        issues.append(
            "Offers use multiple currencies; no conversion or combined total is calculated."
        )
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

    freshness = SupplierInputsFreshnessEvidence(
        root=root,
        project_id=project_id,
        parts_receipt=parts_receipt,
        snapshot_paths=(before, after),
        captured_inputs=inputs,
    )
    freshness.verify()
    target = output or Path("build/supplier-analysis") / f"{project_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt(freshness, project_id, target) as publication:
        directory = publication.staging_directory
        retained = {
            "parts-report.json": (inputs.parts_path, inputs.parts_sha256),
            "before-snapshot.json": (old_input.path, old_input.sha256),
            "after-snapshot.json": (new_input.path, new_input.sha256),
        }
        hashes: dict[str, str] = {}
        for name, (path, expected) in retained.items():
            raw, _ = read_regular_bytes(path, maximum=16 * 1024 * 1024)
            checksum = hashlib.sha256(raw).hexdigest()
            if checksum != expected:
                raise ValueError(f"Selected evidence changed during copy: {name}")
            (directory / name).write_bytes(raw)
            hashes[name] = checksum
        report = SupplierAnalysisReport(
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
            before=old,
            after=new,
            offers=differences,
            unresolved_references=part_quantities.unresolved_references,
            currencies=currencies,
            issues=tuple(issues),
            output_directory=str(publication.output_directory),
        )
        (directory / "index.html").write_text(
            render_supplier_analysis(report),
            encoding="utf-8",
        )
        hashes["index.html"] = digest(directory / "index.html")
        report = report.model_copy(
            update={"artifacts_sha256": freeze_path_digest_inventory(hashes)}
        )
        write_model(directory / "supplier-analysis.json", report)
    return report
