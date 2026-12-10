"""Check source-reviewed connector supply pins are represented in power maps."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage_models import ConnectorCoverageReport
from .connector_coverage_source import connector_coverage_from_project
from .discovery import ProjectConfig
from .electrical_report_models import ElectricalCheck
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .power_connectivity_models import PowerConnectivityAnalysis

_CHECK_ID = "power-connectivity/connector-supply-coverage"


def source_bound_power_connectivity_connector_supply_coverage_check(
    root: Path,
    config: ProjectConfig,
    spec: PowerConnectivityAnalysis,
    observed: NetlistContract | None,
    *,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest | None,
) -> ElectricalCheck:
    """Bind reviewed connector supply roles to the current native pin inventory."""
    if spec.connector_supply_scope is None:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail="Connector supply coverage is not enabled in the power-connectivity contract.",
        )
    if observed is None or netlist_sha256 is None or project_manifest_sha256 is None:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail="No current source-bound netlist and project manifest for connector supply coverage.",
        )
    try:
        coverage = connector_coverage_from_project(
            root,
            config,
            observed,
            netlist_sha256=netlist_sha256,
            project_manifest_sha256=project_manifest_sha256,
        )
    except (OSError, ValueError, TypeError) as exc:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail=f"Could not capture source-bound connector supply coverage: {exc}",
        )
    if (
        coverage.netlist_sha256 != netlist_sha256
        or coverage.project_manifest_sha256 != project_manifest_sha256
    ):
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail=(
                "Connector coverage identities do not match the current native netlist and "
                "project manifest."
            ),
        )
    return power_connectivity_connector_supply_coverage_check(spec, coverage)


def power_connectivity_connector_supply_coverage_check(
    spec: PowerConnectivityAnalysis,
    connector_coverage: ConnectorCoverageReport,
) -> ElectricalCheck:
    """Require every reviewed connector supply pin in the explicit power map."""
    if spec.connector_supply_scope is None:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail="Connector supply coverage is not enabled in the power-connectivity contract.",
        )
    if (
        connector_coverage.netlist_sha256 is None
        or connector_coverage.project_manifest_sha256 is None
    ):
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail="Connector supply coverage lacks its native netlist or project-manifest digest.",
        )
    source_identity = (
        f"netlist sha256={connector_coverage.netlist_sha256}; "
        f"project manifest sha256={connector_coverage.project_manifest_sha256}"
    )
    if connector_coverage.interface_catalog_path is not None:
        source_identity += (
            f"; interface catalog {connector_coverage.interface_catalog_path} "
            f"sha256={connector_coverage.interface_catalog_sha256 or 'missing'}"
        )
    source_identity += "."
    if connector_coverage.status != "COMPLETE":
        issue = (
            f"; issue={connector_coverage.issue}" if connector_coverage.issue is not None else ""
        )
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail=(
                "Connector inventory and role mapping must be complete before power-map coverage "
                f"can pass; connector coverage status={connector_coverage.status}{issue}; "
                f"{source_identity}"
            ),
        )

    connector_supply_pins: dict[str, str] = {}
    invalid_open_pins: list[str] = []
    reasoned_open_pin_keys: set[str] = set()
    for entry in connector_coverage.entries:
        if entry.status == "NOT_APPLICABLE":
            continue
        if entry.status != "COVERED":
            return ElectricalCheck(
                id=_CHECK_ID,
                status="FAIL",
                detail=(
                    f"Connector {entry.reference} has no complete interface role disposition; "
                    f"{source_identity}"
                ),
            )
        for pin in entry.mapped_pins:
            if pin.role != "supply":
                continue
            key = pin.component_pin.casefold()
            if pin.unconnected_reason is not None:
                if pin.nets:
                    invalid_open_pins.append(pin.component_pin)
                reasoned_open_pin_keys.add(key)
                continue
            connector_supply_pins[key] = pin.component_pin

    if connector_supply_pins and (
        connector_coverage.interface_catalog_path is None
        or connector_coverage.interface_catalog_sha256 is None
    ):
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail=(
                "Supply-role pins lack a source-bound interface-catalog identity; "
                f"{source_identity}"
            ),
        )

    power_map_nets = {
        pin.casefold(): rail.net
        for rail in spec.rails
        for group in rail.source_groups
        for endpoint in group.endpoints
        for pin in endpoint.pins
    }
    power_map_nets.update(
        {
            pin.casefold(): rail.net
            for rail in spec.rails
            for load in rail.loads
            for endpoint in load.endpoints
            for pin in endpoint.pins
        }
    )
    uncovered = tuple(
        sorted(
            (pin for key, pin in connector_supply_pins.items() if key not in power_map_nets),
            key=str.casefold,
        )
    )
    coverage_net_by_pin = {
        pin.component_pin.casefold(): pin.nets
        for entry in connector_coverage.entries
        for pin in entry.mapped_pins
        if pin.role == "supply"
    }
    mismatched_nets = tuple(
        sorted(
            [
                f"{pin} assigned to {', '.join(coverage_net_by_pin[key]) or 'unconnected'}; "
                f"expected {power_map_nets[key]}"
                for key, pin in connector_supply_pins.items()
                if key in power_map_nets and coverage_net_by_pin[key] != (power_map_nets[key],)
            ],
            key=str.casefold,
        )
    )
    mapped_open_pins = tuple(
        sorted(
            (
                pin.component_pin
                for entry in connector_coverage.entries
                for pin in entry.mapped_pins
                if pin.component_pin.casefold() in reasoned_open_pin_keys
                and pin.component_pin.casefold() in power_map_nets
            ),
            key=str.casefold,
        )
    )
    if invalid_open_pins or uncovered or mismatched_nets or mapped_open_pins:
        details: list[str] = []
        if uncovered:
            details.append(
                f"supply pins missing from power-connectivity endpoints={list(uncovered)}"
            )
        if mismatched_nets:
            details.append(
                f"supply pin net assignments disagree with the power map={list(mismatched_nets)}"
            )
        if invalid_open_pins:
            details.append(
                "supply pins have an intentional-open reason but remain net-assigned="
                f"{sorted(invalid_open_pins, key=str.casefold)}"
            )
        if mapped_open_pins:
            details.append(
                "reasoned-open supply pins remain in power-connectivity endpoints="
                f"{list(mapped_open_pins)}"
            )
        return ElectricalCheck(
            id=_CHECK_ID,
            status="FAIL",
            detail=f"{' ; '.join(details)}; {source_identity}",
        )

    reviewed = len(connector_supply_pins)
    detail = (
        f"All {reviewed} source-reviewed connector supply pins are represented in the "
        "power-connectivity map"
        if reviewed
        else "The complete source-reviewed connector inventory has no connected supply-role pins"
    )
    return ElectricalCheck(
        id=_CHECK_ID,
        status="PASS",
        detail=f"{detail}; {source_identity}",
    )
