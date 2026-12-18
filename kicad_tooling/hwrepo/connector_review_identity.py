"""Detect ambiguous project connector-review references."""

from collections import Counter

from .connector_coverage_models import ConnectorCoverageEntry, ConnectorInterfaceReview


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
