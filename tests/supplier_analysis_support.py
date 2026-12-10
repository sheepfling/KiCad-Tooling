"""Synthetic source-bound BOM and dated supplier snapshot inputs."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import cast

import pytest

from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.discovery import load_registry
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    PurchasingComponent,
    PurchasingLine,
    PurchasingPlan,
    PurchasingReport,
)
from kicad_tooling.hwrepo.part_catalog_models import PartsCatalog
from kicad_tooling.hwrepo.project_source_identity import current_project_source_identity
from kicad_tooling.hwrepo.purchasing_preference_models import PurchasingPreferences
from kicad_tooling.hwrepo.sourcing_models import SourcingSnapshot, SupplierOffer
from kicad_tooling.hwrepo.supplier_analysis_models import SupplierAnalysisReport
from kicad_tooling.hwrepo.supplier_timeline_models import SupplierTimelineReport

SupplierReport = SupplierAnalysisReport | SupplierTimelineReport


def assert_supplier_digest_inventories_are_frozen(report: SupplierReport) -> None:
    """Check immutable source, input, and artifact maps with the same JSON objects."""
    field_names = (
        "parts_source_hashes",
        "parts_input_hashes",
        "artifacts_sha256",
    )
    serialized = {name: dict(getattr(report, name)) for name in field_names}
    payload = report.model_dump(mode="python")
    restored = type(report).model_validate(payload)
    for name in field_names:
        inventory = getattr(restored, name)
        assert isinstance(inventory, MappingProxyType)
        assert dict(inventory) == serialized[name]
        assert restored.model_dump(mode="json")[name] == serialized[name]
        assert isinstance(payload[name], dict)
        payload[name].clear()
        assert dict(inventory) == serialized[name]
        key = next(iter(inventory))
        with pytest.raises(TypeError):
            cast(dict[str, str], inventory)[key] = "0" * 64


def supplier_inputs(root: Path, *, unresolved: bool = False) -> tuple[Path, Path, Path, str]:
    """Create a minimal saved BOM and two known-good sourcing snapshots."""
    catalog = load_registry(root).catalogs.parts
    part_id = read_model(repo_path(root, catalog), PartsCatalog).parts[0].id
    current = current_project_source_identity(root, "controller")
    source_path, source_hash = next(iter(current.source_hashes.items()))
    directory = root / "build/parts/supplier-analysis"
    directory.mkdir(parents=True)
    netlist = directory / "netlist.xml"
    netlist.write_text("<export><components/></export>", encoding="utf-8")
    components = (
        PurchasingComponent(reference="R1", value="1k", footprint="Res:F", part_id=part_id),
        *(
            (PurchasingComponent(reference="R2", value="?", footprint="Res:F"),)
            if unresolved
            else ()
        ),
    )
    line = PurchasingLine(
        part_id=part_id,
        revision="A",
        manufacturer="Example",
        mpn="EXAMPLE-1",
        footprint="Res:F",
        references=("R1",),
        per_board=1,
        required=7,
        spares=0,
        quantity=7,
        order_number="EXAMPLE-1",
        order_number_kind="MPN",
        search_url="https://example.invalid/part",
    )
    parts = PurchasingReport(
        project_id="controller",
        status="NEEDS_PARTS" if unresolved else "READY_FOR_ORDER_REVIEW",
        plan=PurchasingPlan(
            status="NEEDS_PARTS" if unresolved else "READY_FOR_ORDER_REVIEW",
            preferences=PurchasingPreferences(),
            components=components,
            lines=(line,),
            findings=(),
        ),
        source_hashes={source_path: source_hash},
        input_hashes={
            "examples/projects/controller/project.json": digest(
                root / "examples/projects/controller/project.json"
            )
        },
        netlist_sha256=digest(netlist),
        receipt_dir=str(directory),
    )
    receipt = directory / "report.json"
    write_model(receipt, parts)

    def offer(
        offer_id: str,
        supplier: str,
        currency: str,
        price: int | None,
        minimum: int | None,
        multiple: int | None,
    ) -> SupplierOffer:
        return SupplierOffer(
            id=offer_id,
            part_id=part_id,
            supplier=supplier,
            supplier_sku=f"{supplier}-SKU",
            source_url="https://example.invalid/offer",
            region="US",
            currency=currency,
            quantity_break=5,
            unit_price_minor=price,
            availability="recorded availability only",
            minimum_order_quantity=minimum,
            package_multiple=multiple,
        )

    old = SourcingSnapshot(
        snapshot_id="supplier-before",
        source_commit="a" * 40,
        observed_at=datetime(2026, 10, 20, tzinfo=UTC),
        offers=(offer("usd-before", "Supplier-A", "USD", 120, 10, 5),),
    )
    new = SourcingSnapshot(
        snapshot_id="supplier-after",
        source_commit="b" * 40,
        observed_at=datetime(2026, 10, 29, tzinfo=UTC),
        offers=(
            offer("usd-after", "Supplier-A", "USD", 100, 10, 5),
            offer("eur-missing", "Supplier-B", "EUR", None, 1, 1),
            offer("usd-unknown-pack", "Supplier-C", "USD", 110, None, None),
        ),
    )
    before = root / "build/sourcing/before.json"
    after = root / "build/sourcing/after.json"
    before.parent.mkdir(parents=True)
    write_model(before, old)
    write_model(after, new)
    return receipt, before, after, part_id


def mark_parts_input_unavailable(root: Path, receipt: Path) -> str:
    """Add one source-bound receipt input that resolves through a forbidden symlink."""
    parts = read_model(receipt, PurchasingReport)
    target = root.parent / "outside-supplier-input.json"
    target.write_text("{}\n", encoding="utf-8")
    relative = "external-catalog/linked-parts.json"
    linked = root / relative
    linked.parent.mkdir(parents=True, exist_ok=True)
    linked.symlink_to(target)
    input_hashes = dict(parts.input_hashes)
    input_hashes[relative] = digest(target)
    write_model(receipt, parts.model_copy(update={"input_hashes": input_hashes}))
    return relative


def supplier_timeline_snapshots(root: Path, before: Path, after: Path) -> tuple[Path, Path]:
    """Add a middle offer change and a future copy with an offer removal."""
    old = read_model(before, SourcingSnapshot)
    recent = read_model(after, SourcingSnapshot)
    base_offer = old.offers[0]
    middle = SourcingSnapshot(
        snapshot_id="supplier-middle",
        source_commit="c" * 40,
        observed_at=datetime(2026, 10, 26, tzinfo=UTC),
        offers=(
            base_offer.model_copy(
                update={"id": "eur-middle", "currency": "EUR", "unit_price_minor": 95}
            ),
            base_offer.model_copy(
                update={
                    "id": "supplier-d-middle",
                    "supplier": "Supplier-D",
                    "supplier_sku": "Supplier-D-SKU",
                    "unit_price_minor": 80,
                }
            ),
        ),
    )
    future = recent.model_copy(
        update={
            "snapshot_id": "supplier-future",
            "source_commit": "d" * 40,
            "observed_at": datetime(2026, 11, 2, tzinfo=UTC),
            "offers": tuple(
                offer.model_copy(
                    update={
                        "id": f"future-{offer.id}",
                        **({"unit_price_minor": 90} if offer.supplier == "Supplier-A" else {}),
                    }
                )
                for offer in recent.offers
                if offer.supplier != "Supplier-C"
            ),
        }
    )
    middle_path = root / "build/sourcing/middle.json"
    future_path = root / "build/sourcing/future.json"
    write_model(middle_path, middle)
    write_model(future_path, future)
    return middle_path, future_path
