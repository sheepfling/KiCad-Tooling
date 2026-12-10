"""Project-authored component topology map coverage resolution."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .connector_return_distribution import scan_connector_return_distribution_map
from .connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionMap,
)
from .crystal_network_models import CrystalNetworkCoverageReport, CrystalNetworkMap
from .crystal_networks import scan_crystal_network_map
from .design_lint_component_map_identity import (
    bind_component_map_identity,
    component_map_sha256,
    missing_component_netlist_issue,
    stale_component_netlist_coverage_issue,
)
from .design_lint_i2c_address_coverage import resolve_i2c_address_coverage
from .design_lint_policy_models import DesignLintPolicy
from .i2c_address_models import I2cAddressCoverageReport
from .interface_catalog_models import InterfaceCatalogSourceIdentity
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .rc_filter_models import RcFilterCoverageReport, RcFilterMap
from .rc_filters import scan_rc_filter_map
from .regulator_feedback import scan_regulator_feedback_map
from .regulator_feedback_models import RegulatorFeedbackCoverageReport, RegulatorFeedbackMap
from .signal_divider_models import SignalDividerCoverageReport, SignalDividerMap
from .signal_dividers import scan_signal_divider_map


@dataclass(frozen=True, slots=True)
class ComponentMapCoverage:
    """Coverage reports for authored component-level topology maps."""

    i2c_address: I2cAddressCoverageReport
    crystal_network: CrystalNetworkCoverageReport
    regulator_feedback: RegulatorFeedbackCoverageReport
    signal_divider: SignalDividerCoverageReport
    rc_filter: RcFilterCoverageReport
    connector_return_distribution: ConnectorReturnDistributionCoverageReport


@dataclass(frozen=True, slots=True)
class ComponentMapCoverageInputs:
    """Optional source-bound map results entering component coverage resolution."""

    connector_coverage: ConnectorCoverageReport | None = None
    i2c_address_coverage: I2cAddressCoverageReport | None = None
    crystal_network_coverage: CrystalNetworkCoverageReport | None = None
    regulator_feedback_coverage: RegulatorFeedbackCoverageReport | None = None
    signal_divider_coverage: SignalDividerCoverageReport | None = None
    rc_filter_coverage: RcFilterCoverageReport | None = None
    connector_return_distribution_coverage: ConnectorReturnDistributionCoverageReport | None = None


@dataclass(frozen=True, slots=True)
class ComponentMapCoverageRequest:
    """Authored maps, supplied coverage, and source evidence for one resolution."""

    policy: DesignLintPolicy
    observed: NetlistContract | None
    netlist_sha256: Digest | None
    inputs: ComponentMapCoverageInputs


def resolve_connector_coverage_binding(
    coverage: ConnectorCoverageReport | None,
    current_netlist_sha256: Digest | None,
    current_interface_catalog_source_identity: InterfaceCatalogSourceIdentity | None = None,
) -> ConnectorCoverageReport | None:
    """Require connector coverage to match its current native and catalog sources."""
    if coverage is None or coverage.status == "BLOCKED":
        return coverage
    issues: list[str] = []
    if coverage.netlist_sha256 != current_netlist_sha256:
        issues.append("Connector coverage is not bound to the current native netlist hash.")
    if coverage.uses_interface_catalog:
        if current_interface_catalog_source_identity is None:
            issues.append("Current interface catalog source identity is unavailable.")
        elif (
            coverage.interface_catalog_path != current_interface_catalog_source_identity.path
            or coverage.interface_catalog_sha256 != current_interface_catalog_source_identity.sha256
        ):
            issues.append("Connector coverage is not bound to the current interface catalog.")
    if not issues:
        return coverage
    return ConnectorCoverageReport(
        status="BLOCKED",
        scope=coverage.scope,
        netlist_sha256=coverage.netlist_sha256,
        project_interfaces=coverage.project_interfaces,
        inventory_review_basis=coverage.inventory_review_basis,
        interface_catalog_path=coverage.interface_catalog_path,
        interface_catalog_sha256=coverage.interface_catalog_sha256,
        catalog_issues=coverage.catalog_issues,
        issue=" ".join(issues),
    )


def resolve_component_map_coverage(request: ComponentMapCoverageRequest) -> ComponentMapCoverage:
    """Evaluate each configured map against the exact source-bound netlist."""
    observed = request.observed
    netlist_sha256 = request.netlist_sha256 if observed is not None else None
    policy = request.policy
    inputs = request.inputs
    return ComponentMapCoverage(
        i2c_address=resolve_i2c_address_coverage(
            policy.i2c_address_map, inputs.i2c_address_coverage, observed, netlist_sha256
        ),
        crystal_network=_resolve_crystal_network_coverage(
            policy.crystal_network_map, inputs.crystal_network_coverage, observed, netlist_sha256
        ),
        regulator_feedback=_resolve_regulator_feedback_coverage(
            policy.regulator_feedback_map,
            inputs.regulator_feedback_coverage,
            observed,
            netlist_sha256,
        ),
        signal_divider=_resolve_signal_divider_coverage(
            policy.signal_divider_map, inputs.signal_divider_coverage, observed, netlist_sha256
        ),
        rc_filter=_resolve_rc_filter_coverage(
            policy.rc_filter_map, inputs.rc_filter_coverage, observed, netlist_sha256
        ),
        connector_return_distribution=_resolve_connector_return_distribution_coverage(
            policy.connector_return_distribution_map,
            inputs.connector_return_distribution_coverage,
            inputs.connector_coverage,
            observed,
            netlist_sha256,
        ),
    )


def _resolve_crystal_network_coverage(
    authored_map: CrystalNetworkMap | None,
    coverage: CrystalNetworkCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> CrystalNetworkCoverageReport:
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = CrystalNetworkCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = CrystalNetworkCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("crystal network", observed),
            )
        else:
            try:
                coverage = scan_crystal_network_map(authored_map, observed, netlist_sha256)
            except (OSError, ValueError, TypeError) as exc:
                coverage = CrystalNetworkCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    issue=f"Could not compare the crystal network map with native evidence: {exc}",
                )
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "Crystal network"
    )
    if issue is not None:
        coverage = CrystalNetworkCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    return bind_component_map_identity(coverage, map_sha256, "Crystal network")


def _resolve_regulator_feedback_coverage(
    authored_map: RegulatorFeedbackMap | None,
    coverage: RegulatorFeedbackCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> RegulatorFeedbackCoverageReport:
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = RegulatorFeedbackCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = RegulatorFeedbackCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("regulator feedback", observed),
            )
        else:
            try:
                coverage = scan_regulator_feedback_map(authored_map, observed, netlist_sha256)
            except (OSError, ValueError, TypeError) as exc:
                coverage = RegulatorFeedbackCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    issue=f"Could not compare the regulator feedback map with native evidence: {exc}",
                )
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "Regulator feedback"
    )
    if issue is not None:
        coverage = RegulatorFeedbackCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    return bind_component_map_identity(coverage, map_sha256, "Regulator feedback")


def _resolve_signal_divider_coverage(
    authored_map: SignalDividerMap | None,
    coverage: SignalDividerCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> SignalDividerCoverageReport:
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = SignalDividerCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = SignalDividerCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("signal divider", observed),
            )
        else:
            try:
                coverage = scan_signal_divider_map(authored_map, observed, netlist_sha256)
            except (OSError, ValueError, TypeError) as exc:
                coverage = SignalDividerCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    issue=f"Could not compare the signal-divider map with native evidence: {exc}",
                )
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "Signal-divider"
    )
    if issue is not None:
        coverage = SignalDividerCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    return bind_component_map_identity(coverage, map_sha256, "Signal divider")


def _resolve_rc_filter_coverage(
    authored_map: RcFilterMap | None,
    coverage: RcFilterCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> RcFilterCoverageReport:
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = RcFilterCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = RcFilterCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("RC filter", observed),
            )
        else:
            try:
                coverage = scan_rc_filter_map(authored_map, observed, netlist_sha256)
            except (OSError, ValueError, TypeError) as exc:
                coverage = RcFilterCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    issue=f"Could not compare the RC filter map with native evidence: {exc}",
                )
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "RC filter"
    )
    if issue is not None:
        coverage = RcFilterCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    return bind_component_map_identity(coverage, map_sha256, "RC filter")


def _resolve_connector_return_distribution_coverage(
    authored_map: ConnectorReturnDistributionMap | None,
    coverage: ConnectorReturnDistributionCoverageReport | None,
    connector_coverage: ConnectorCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> ConnectorReturnDistributionCoverageReport:
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = ConnectorReturnDistributionCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = ConnectorReturnDistributionCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("connector return-distribution", observed),
            )
        else:
            try:
                coverage = scan_connector_return_distribution_map(
                    authored_map, connector_coverage, netlist_sha256
                )
            except (OSError, ValueError, TypeError) as exc:
                coverage = ConnectorReturnDistributionCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    interface_catalog_sha256=(
                        None
                        if connector_coverage is None
                        else connector_coverage.interface_catalog_sha256
                    ),
                    issue=(
                        "Could not compare the connector return-distribution map with "
                        f"source-bound evidence: {exc}"
                    ),
                )
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "Connector return-distribution"
    )
    catalog_sha256 = (
        None if connector_coverage is None else connector_coverage.interface_catalog_sha256
    )
    if (
        issue is None
        and coverage.status in {"COMPLETE", "INCOMPLETE"}
        and coverage.interface_catalog_sha256 != catalog_sha256
    ):
        issue = "Connector return-distribution coverage uses a different or unavailable interface catalog hash."
    return bind_component_map_identity(
        coverage, map_sha256, "Connector return-distribution", issue=issue
    )
