"""Canonical identities for authored component-coverage maps."""

from __future__ import annotations

import hashlib
from typing import TypeAlias, overload

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionMap,
)
from kicad_tooling.hwrepo.crystal_network_models import (
    CrystalNetworkCoverageReport,
    CrystalNetworkMap,
)
from kicad_tooling.hwrepo.i2c_address_models import (
    I2cAddressCoverageReport,
    I2cAddressMap,
    I2cUnmappedResponderCoverage,
)
from kicad_tooling.hwrepo.model_primitives import Digest
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.rc_filter_models import RcFilterCoverageReport, RcFilterMap
from kicad_tooling.hwrepo.regulator_feedback_models import (
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
)
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerCoverageReport, SignalDividerMap

ComponentCoverageMap: TypeAlias = (
    I2cAddressMap
    | CrystalNetworkMap
    | RegulatorFeedbackMap
    | SignalDividerMap
    | RcFilterMap
    | ConnectorReturnDistributionMap
)
ComponentCoverageReport: TypeAlias = (
    I2cAddressCoverageReport
    | CrystalNetworkCoverageReport
    | RegulatorFeedbackCoverageReport
    | SignalDividerCoverageReport
    | RcFilterCoverageReport
    | ConnectorReturnDistributionCoverageReport
)


def component_map_sha256(requirements: ComponentCoverageMap) -> Digest:
    """Hash the validated, typed representation evaluated by a component scanner."""
    encoded = requirements.model_dump_json().encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@overload
def bind_component_map_identity(
    coverage: I2cAddressCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> I2cAddressCoverageReport: ...


@overload
def bind_component_map_identity(
    coverage: CrystalNetworkCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> CrystalNetworkCoverageReport: ...


@overload
def bind_component_map_identity(
    coverage: RegulatorFeedbackCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> RegulatorFeedbackCoverageReport: ...


@overload
def bind_component_map_identity(
    coverage: SignalDividerCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> SignalDividerCoverageReport: ...


@overload
def bind_component_map_identity(
    coverage: RcFilterCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> RcFilterCoverageReport: ...


@overload
def bind_component_map_identity(
    coverage: ConnectorReturnDistributionCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> ConnectorReturnDistributionCoverageReport: ...


def bind_component_map_identity(
    coverage: ComponentCoverageReport,
    current_map_sha256: Digest | None,
    coverage_name: str,
    issue: str | None = None,
) -> ComponentCoverageReport:
    """Block coverage that no longer belongs to the configured authored map."""
    if issue is None:
        issue = _component_map_identity_issue(
            coverage.status,
            coverage.map_sha256,
            current_map_sha256,
            coverage_name,
        )
    if issue is None:
        return coverage
    map_sha256 = current_map_sha256 if coverage.status == "NOT_REQUESTED" else coverage.map_sha256
    if isinstance(coverage, I2cAddressCoverageReport):
        inventory = coverage.unmapped_responder_coverage
        return I2cAddressCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            unmapped_responder_coverage=I2cUnmappedResponderCoverage(
                status="BLOCKED",
                address_map_sha256=map_sha256,
                netlist_sha256=inventory.netlist_sha256,
                responders=inventory.responders,
                issue=issue,
            ),
            issue=issue,
        )
    if isinstance(coverage, CrystalNetworkCoverageReport):
        return CrystalNetworkCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    if isinstance(coverage, RegulatorFeedbackCoverageReport):
        return RegulatorFeedbackCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    if isinstance(coverage, SignalDividerCoverageReport):
        return SignalDividerCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    if isinstance(coverage, RcFilterCoverageReport):
        return RcFilterCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
    return ConnectorReturnDistributionCoverageReport(
        status="BLOCKED",
        scope=coverage.scope,
        map_sha256=map_sha256,
        netlist_sha256=coverage.netlist_sha256,
        interface_catalog_sha256=coverage.interface_catalog_sha256,
        issue=issue,
    )


def _component_map_identity_issue(
    status: str,
    coverage_map_sha256: Digest | None,
    current_map_sha256: Digest | None,
    coverage_name: str,
) -> str | None:
    if status == "NOT_REQUESTED":
        if current_map_sha256 is not None:
            return f"Configured {coverage_name} map has no source-bound comparison coverage."
        return None
    if status not in {"COMPLETE", "INCOMPLETE"}:
        return None
    if current_map_sha256 is None:
        return f"{coverage_name} coverage has no currently configured authored map."
    if coverage_map_sha256 != current_map_sha256:
        return f"{coverage_name} coverage uses a different or unavailable authored map hash."
    return None


def missing_component_netlist_issue(
    coverage_name: str,
    observed: NetlistContract | None,
) -> str:
    """Explain which source-bound netlist input is missing from map coverage."""
    if observed is None:
        return f"Source-bound native netlist evidence is unavailable for {coverage_name} review"
    return f"Source-bound native netlist hash is unavailable for {coverage_name} review"


def stale_component_netlist_coverage_issue(
    status: str,
    coverage_netlist_sha256: Digest | None,
    current_netlist_sha256: Digest | None,
    coverage_name: str,
) -> str | None:
    """Reject completed coverage that belongs to a different native netlist."""
    if status not in {"COMPLETE", "INCOMPLETE"}:
        return None
    if current_netlist_sha256 is None or coverage_netlist_sha256 != current_netlist_sha256:
        return f"{coverage_name} coverage uses a different or unavailable native netlist hash."
    return None
