"""Typed connector return evidence reconstructed from a saved report."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .connector_coverage_models import ConnectorCoverageReport
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ConnectorReturnCoverageEvidence:
    """Connector return coverage and the interface catalog identity it uses."""

    distribution: ConnectorReturnDistributionCoverageReport
    interface_catalog_sha256: Digest | None


class ConnectorReturnEvidenceSource(Protocol):
    """Report fields used to restore connector return validation evidence."""

    connector_return_distribution: ConnectorReturnDistributionCoverageReport
    connector_coverage: ConnectorCoverageReport | None


def connector_return_coverage_evidence_from_report(
    report: ConnectorReturnEvidenceSource,
) -> ConnectorReturnCoverageEvidence:
    """Bind return distribution evidence to the report's interface catalog."""
    connector_coverage = report.connector_coverage
    return ConnectorReturnCoverageEvidence(
        distribution=report.connector_return_distribution,
        interface_catalog_sha256=(
            None if connector_coverage is None else connector_coverage.interface_catalog_sha256
        ),
    )
