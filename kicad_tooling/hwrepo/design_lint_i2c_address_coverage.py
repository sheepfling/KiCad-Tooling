"""Resolve source-bound coverage for authored I2C address maps."""

from __future__ import annotations

from typing import Literal

from .design_lint_component_map_identity import (
    bind_component_map_identity,
    component_map_sha256,
    missing_component_netlist_issue,
    stale_component_netlist_coverage_issue,
)
from .i2c_address_models import (
    I2cAddressCoverageReport,
    I2cAddressMap,
    I2cUnmappedResponderCoverage,
)
from .i2c_addressing import scan_i2c_address_map, scan_unmapped_i2c_responder_coverage
from .model_primitives import Digest, NonEmptyText
from .netlist_contract_models import NetlistContract


def resolve_i2c_address_coverage(
    authored_map: I2cAddressMap | None,
    coverage: I2cAddressCoverageReport | None,
    observed: NetlistContract | None,
    netlist_sha256: Digest | None,
) -> I2cAddressCoverageReport:
    """Bind authored address coverage and responder inventory to current sources."""
    map_sha256 = None if authored_map is None else component_map_sha256(authored_map)
    if coverage is None:
        if authored_map is None:
            coverage = I2cAddressCoverageReport()
        elif observed is None or netlist_sha256 is None:
            coverage = I2cAddressCoverageReport(
                status="BLOCKED",
                map_sha256=map_sha256,
                issue=missing_component_netlist_issue("I2C address", observed),
            )
        else:
            try:
                coverage = scan_i2c_address_map(authored_map, observed, netlist_sha256)
            except (OSError, ValueError, TypeError) as exc:
                coverage = I2cAddressCoverageReport(
                    status="BLOCKED",
                    map_sha256=map_sha256,
                    netlist_sha256=netlist_sha256,
                    issue=f"Could not compare the I2C address map with native evidence: {exc}",
                )
    if authored_map is not None and coverage.status == "NOT_REQUESTED":
        coverage = I2cAddressCoverageReport(
            status="BLOCKED",
            map_sha256=map_sha256,
            netlist_sha256=netlist_sha256,
            issue="Configured I2C address map has no source-bound comparison coverage",
        )
    coverage = bind_component_map_identity(coverage, map_sha256, "I2C address")
    issue = stale_component_netlist_coverage_issue(
        coverage.status, coverage.netlist_sha256, netlist_sha256, "I2C address"
    )
    if (
        issue is None
        and coverage.status in {"COMPLETE", "INCOMPLETE"}
        and coverage.map_sha256 != map_sha256
    ):
        issue = "I2C address coverage uses a different or unavailable authored map hash."
    if issue is not None:
        inventory = I2cUnmappedResponderCoverage(
            status="BLOCKED",
            address_map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            issue=issue,
        )
        coverage = I2cAddressCoverageReport(
            status="BLOCKED",
            scope=coverage.scope,
            map_sha256=coverage.map_sha256,
            netlist_sha256=coverage.netlist_sha256,
            unmapped_responder_coverage=inventory,
            issue=issue,
        )
    else:
        inventory = coverage.unmapped_responder_coverage
        if inventory.status == "NOT_REQUESTED":
            if coverage.status == "BLOCKED" and (
                coverage.map_sha256 != map_sha256 or coverage.netlist_sha256 != netlist_sha256
            ):
                inventory_issue = "Blocked I2C coverage does not bind the current map and netlist"
                inventory = I2cUnmappedResponderCoverage(
                    status="BLOCKED",
                    address_map_sha256=coverage.map_sha256,
                    netlist_sha256=coverage.netlist_sha256,
                    issue=inventory_issue,
                )
            elif observed is None or netlist_sha256 is None:
                inventory_issue = missing_component_netlist_issue(
                    "I2C responder inventory", observed
                )
                inventory = I2cUnmappedResponderCoverage(
                    status="BLOCKED",
                    address_map_sha256=coverage.map_sha256,
                    netlist_sha256=coverage.netlist_sha256,
                    issue=inventory_issue,
                )
            else:
                try:
                    inventory = scan_unmapped_i2c_responder_coverage(
                        observed,
                        authored_map,
                        netlist_sha256,
                    )
                except (OSError, ValueError, TypeError) as exc:
                    inventory_issue = f"Could not scan native I2C responder inventory: {exc}"
                    inventory = I2cUnmappedResponderCoverage(
                        status="BLOCKED",
                        address_map_sha256=coverage.map_sha256,
                        netlist_sha256=coverage.netlist_sha256,
                        issue=inventory_issue,
                    )
            if inventory.status == "BLOCKED" and coverage.status != "BLOCKED":
                coverage = _replace_i2c_coverage(
                    coverage,
                    status="BLOCKED",
                    unmapped_responder_coverage=inventory,
                    issue=inventory.issue,
                )
            elif inventory.status == "BLOCKED":
                coverage = _replace_i2c_coverage(
                    coverage,
                    unmapped_responder_coverage=inventory,
                )
            else:
                parent_netlist_sha256 = (
                    coverage.netlist_sha256
                    if coverage.status in {"COMPLETE", "INCOMPLETE"}
                    else netlist_sha256
                )
                coverage = _replace_i2c_coverage(
                    coverage,
                    netlist_sha256=parent_netlist_sha256,
                    unmapped_responder_coverage=inventory,
                )
        elif inventory.status == "COMPLETE":
            if (inventory.address_map_sha256, inventory.netlist_sha256) != (
                map_sha256,
                netlist_sha256,
            ):
                inventory_issue = "I2C responder inventory uses a different authored map or netlist"
                inventory = I2cUnmappedResponderCoverage(
                    status="BLOCKED",
                    address_map_sha256=coverage.map_sha256,
                    netlist_sha256=coverage.netlist_sha256,
                    responders=inventory.responders,
                    issue=inventory_issue,
                )
                coverage = _replace_i2c_coverage(
                    coverage,
                    status="BLOCKED",
                    unmapped_responder_coverage=inventory,
                    issue=inventory_issue,
                )
        elif coverage.status != "BLOCKED":
            coverage = _replace_i2c_coverage(
                coverage,
                status="BLOCKED",
                issue=inventory.issue,
            )

    if (
        coverage.unmapped_responder_coverage.status == "COMPLETE"
        and coverage.unmapped_responder_coverage.address_map_sha256 != map_sha256
    ):
        inventory_issue = "I2C responder inventory uses a different authored map"
        coverage = _replace_i2c_coverage(
            coverage,
            status="BLOCKED",
            unmapped_responder_coverage=I2cUnmappedResponderCoverage(
                status="BLOCKED",
                address_map_sha256=coverage.map_sha256,
                netlist_sha256=coverage.netlist_sha256,
                responders=coverage.unmapped_responder_coverage.responders,
                issue=inventory_issue,
            ),
            issue=inventory_issue,
        )
    return coverage


def _replace_i2c_coverage(
    coverage: I2cAddressCoverageReport,
    *,
    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] | None = None,
    netlist_sha256: Digest | None = None,
    unmapped_responder_coverage: I2cUnmappedResponderCoverage | None = None,
    issue: NonEmptyText | None = None,
) -> I2cAddressCoverageReport:
    """Rebuild through the report validator using named, typed state changes."""
    return I2cAddressCoverageReport(
        status=coverage.status if status is None else status,
        scope=coverage.scope,
        map_sha256=coverage.map_sha256,
        netlist_sha256=coverage.netlist_sha256 if netlist_sha256 is None else netlist_sha256,
        entries=coverage.entries,
        unmapped_responder_coverage=(
            coverage.unmapped_responder_coverage
            if unmapped_responder_coverage is None
            else unmapped_responder_coverage
        ),
        issues=coverage.issues,
        issue=coverage.issue if issue is None else issue,
    )
