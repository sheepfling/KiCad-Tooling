"""Currency-preserving order quantities, offer costs, and snapshot freshness."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date
from pathlib import Path
from types import MappingProxyType

from .model_primitives import Identifier
from .purchasing_models import PurchasingPlan
from .sourcing import check as check_sourcing
from .sourcing_models import SourcingSnapshot, SupplierOffer
from .supplier_analysis_models import (
    OfferFreshness,
    SupplierAnalysisSnapshot,
    SupplierOfferCost,
)


@dataclass(frozen=True, slots=True)
class SupplierPartQuantitySummary:
    quantities_by_part_id: Mapping[Identifier, int]
    ambiguous_part_ids: frozenset[Identifier]
    unresolved_references: tuple[Identifier, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "quantities_by_part_id", MappingProxyType(dict(self.quantities_by_part_id))
        )
        object.__setattr__(self, "ambiguous_part_ids", frozenset(self.ambiguous_part_ids))
        object.__setattr__(self, "unresolved_references", tuple(self.unresolved_references))


def parts_quantities(
    plan: PurchasingPlan,
) -> SupplierPartQuantitySummary:
    """Return uniquely identified part quantities, ambiguities, and unresolved refs."""
    grouped: dict[Identifier, list[tuple[Identifier, int]]] = {}
    fitted: set[Identifier] = set()
    for line in plan.lines:
        grouped.setdefault(line.part_id, []).append((line.revision, line.quantity))
        fitted.update(line.references)
    ambiguous = frozenset(part_id for part_id, entries in grouped.items() if len(entries) > 1)
    quantities = {
        part_id: entries[0][1] for part_id, entries in grouped.items() if len(entries) == 1
    }
    unresolved = tuple(
        sorted(
            component.reference
            for component in plan.components
            if not component.dnp
            and not component.exclude_from_bom
            and component.reference not in fitted
        )
    )
    return SupplierPartQuantitySummary(
        quantities_by_part_id=quantities,
        ambiguous_part_ids=ambiguous,
        unresolved_references=unresolved,
    )


def cost_supplier_offer(
    offer: SupplierOffer, quantities: SupplierPartQuantitySummary
) -> SupplierOfferCost:
    """Apply only explicit BOM quantity and offer packaging terms."""
    requested = quantities.quantities_by_part_id.get(offer.part_id)
    minimum, multiple = offer.minimum_order_quantity, offer.package_multiple
    order: int | None = None
    extended: int | None = None
    if offer.part_id in quantities.ambiguous_part_ids:
        status = "REVISION_AMBIGUOUS"
    elif requested is None:
        status = "NOT_IN_BOM"
    else:
        if minimum is not None and multiple is not None:
            needed = max(requested, minimum)
            order = ((needed + multiple - 1) // multiple) * multiple
        if offer.unit_price_minor is None:
            status = "MISSING_PRICE"
        elif order is None:
            status = "PACKAGING_UNKNOWN"
        elif order < offer.quantity_break:
            status = "BREAK_NOT_MET"
        else:
            status = "QUOTED"
            extended = order * offer.unit_price_minor
    return SupplierOfferCost(
        offer_id=offer.id,
        part_id=offer.part_id,
        supplier=offer.supplier,
        supplier_sku=offer.supplier_sku,
        region=offer.region,
        source_url=offer.source_url,
        currency=offer.currency,
        quantity_break=offer.quantity_break,
        unit_price_minor=offer.unit_price_minor,
        availability=offer.availability,
        lead_time_days=offer.lead_time_days,
        minimum_order_quantity=minimum,
        package_multiple=multiple,
        requested_quantity=requested,
        order_quantity=order,
        extended_minor=extended,
        status=status,
    )


def offer_freshness(snapshot: SourcingSnapshot, as_of: date, max_age_days: int) -> OfferFreshness:
    observed = snapshot.observed_at.astimezone(UTC).date()
    if observed > as_of:
        return "FUTURE"
    return "STALE" if (as_of - observed).days > max_age_days else "CURRENT"


def snapshot_record(
    root: Path,
    path: Path,
    snapshot: SourcingSnapshot,
    checksum: str,
    as_of: date,
    max_age_days: int,
) -> SupplierAnalysisSnapshot:
    """Retain the selected snapshot's date, Git identity, and local validation state."""
    validation = check_sourcing(root, snapshot)
    return SupplierAnalysisSnapshot(
        snapshot_id=snapshot.snapshot_id,
        path=path.relative_to(root).as_posix(),
        sha256=checksum,
        source_commit=snapshot.source_commit,
        observed_at=snapshot.observed_at,
        freshness=offer_freshness(snapshot, as_of, max_age_days),
        validation_status=validation.status,
        validation_issues=tuple(f"{item.code}: {item.message}" for item in validation.issues),
    )
