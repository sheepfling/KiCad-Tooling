"""Typed connector candidate inputs and source-bound scan requests."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .connector_stateful_contact_models import ConnectorStatefulContactMap
from .design_lint_policy_models import DesignLintPolicy
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .schematic_geometry_types import SchematicNoConnectMarker


@dataclass(frozen=True, slots=True)
class ConnectorCandidateInputs:
    """Connector evidence and explicit review controls for connector rules."""

    coverage: ConnectorCoverageReport | None
    return_distribution: ConnectorReturnDistributionCoverageReport | None
    stateful_contact_map: ConnectorStatefulContactMap | None
    power_output_review_enabled: bool
    schematic_no_connect_markers: tuple[SchematicNoConnectMarker, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "schematic_no_connect_markers", tuple(self.schematic_no_connect_markers)
        )

    def require_policy_projection(
        self,
        policy: DesignLintPolicy,
        *,
        power_output_review_enabled: bool,
    ) -> None:
        """Require authored contacts and mode controls to match their sources."""
        if self.stateful_contact_map != policy.connector_stateful_contact_map:
            raise ValueError("Prepared connector candidates must match the admitted policy map")
        if self.power_output_review_enabled != power_output_review_enabled:
            raise ValueError("Prepared connector candidates must match the admitted rule mode")

    def require_resolved_coverage(
        self,
        *,
        connector_coverage: ConnectorCoverageReport | None,
        return_distribution: ConnectorReturnDistributionCoverageReport,
    ) -> None:
        """Keep connector candidates on the normalized coverage evidence."""
        if self.coverage is not connector_coverage:
            raise ValueError("Connector candidates must share the resolved connector coverage")
        if self.return_distribution != return_distribution:
            raise ValueError("Connector candidates must use resolved return-distribution coverage")


@dataclass(frozen=True, slots=True)
class ConnectorCandidateScanInputs:
    """Bind connector evidence, review scope, and source identity for one scan."""

    observed: NetlistContract
    connector: ConnectorCandidateInputs
    reviewed_connector_references: tuple[str, ...]
    netlist_sha256: Digest | None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )

        coverage = self.connector.coverage
        if (
            coverage is not None
            and coverage.status != "BLOCKED"
            and coverage.netlist_sha256 is not None
            and coverage.netlist_sha256 != self.netlist_sha256
        ):
            raise ValueError("Connector candidate coverage must match the candidate netlist source")

        distribution = self.connector.return_distribution
        if (
            distribution is not None
            and distribution.status in {"COMPLETE", "INCOMPLETE"}
            and distribution.netlist_sha256 != self.netlist_sha256
        ):
            raise ValueError(
                "Connector return-distribution coverage must match the candidate netlist source"
            )
