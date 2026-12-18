"""Detect ambiguous project connector-review references."""

from collections import Counter

from .connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
)
from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_references


def connector_inventory_issue(
    observed: NetlistContract, reference: str, required: bool
) -> tuple[str, ...]:
    if required and incomplete_symbol_references(observed, (f"{reference}.1",)):
        return ("Native connector symbol inventory is not explicitly complete",)
    return ()


def duplicate_connector_review_references(
    reviews: tuple[ConnectorInterfaceReview, ...],
) -> frozenset[str]:
    counts = Counter(item.reference.casefold() for item in reviews)
    return frozenset(reference for reference, count in counts.items() if count > 1)


def duplicate_connector_review_entry(reference: str) -> ConnectorCoverageEntry:
    return ConnectorCoverageEntry(
        reference=reference,
        status="INCOMPLETE",
        issues=("Connector review reference has multiple declarations",),
    )


def duplicate_connector_coverage_references(coverage: ConnectorCoverageReport) -> frozenset[str]:
    counts = Counter(entry.reference.casefold() for entry in coverage.entries)
    return frozenset(reference for reference, count in counts.items() if count > 1)


def unique_covered_connector_entries(
    coverage: ConnectorCoverageReport,
) -> tuple[ConnectorCoverageEntry, ...]:
    duplicates = duplicate_connector_coverage_references(coverage)
    return tuple(
        entry
        for entry in coverage.entries
        if entry.status == "COVERED"
        and entry.interface_id is not None
        and entry.reference.casefold() not in duplicates
    )
