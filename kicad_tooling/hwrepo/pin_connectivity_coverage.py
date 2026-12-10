"""Check complete pin-relationship dispositions for reviewed connectors."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage_models import ConnectorCoverageReport
from .connector_coverage_source import connector_coverage_from_project
from .discovery import ProjectConfig
from .electrical_report_models import ElectricalCheck
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .pin_connectivity_models import PinConnectivityAnalysis


def source_bound_connector_pin_connectivity_coverage_check(
    root: Path,
    config: ProjectConfig,
    spec: PinConnectivityAnalysis,
    observed: NetlistContract | None,
    *,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest | None,
) -> ElectricalCheck:
    """Evaluate connector pin scope against current project and native evidence."""
    if spec.scope != "all_reviewed_connector_pins":
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="NOT_CONFIGURED",
            detail=(
                "Production connector relationship coverage requires scope "
                "all_reviewed_connector_pins."
            ),
        )
    if observed is None or netlist_sha256 is None or project_manifest_sha256 is None:
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail="No current source-bound netlist and project manifest for connector coverage.",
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
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail=f"Could not capture source-bound connector pin coverage: {exc}",
        )
    return connector_pin_connectivity_coverage_check(spec, coverage)


def connector_pin_connectivity_coverage_check(
    spec: PinConnectivityAnalysis,
    connector_coverage: ConnectorCoverageReport,
) -> ElectricalCheck:
    """Require each reviewed connector pin to have a rule or reasoned exception."""
    if (
        connector_coverage.netlist_sha256 is None
        or connector_coverage.project_manifest_sha256 is None
    ):
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail="Connector coverage lacks its native netlist or project-manifest digest.",
        )
    source_parts = [
        f"netlist sha256={connector_coverage.netlist_sha256}",
        f"project manifest sha256={connector_coverage.project_manifest_sha256}",
    ]
    if (
        connector_coverage.interface_catalog_path is not None
        and connector_coverage.interface_catalog_sha256 is not None
    ):
        source_parts.append(
            "interface catalog "
            f"{connector_coverage.interface_catalog_path} "
            f"sha256={connector_coverage.interface_catalog_sha256}"
        )
    source_identity = "; ".join(source_parts) + "."
    if connector_coverage.status != "COMPLETE":
        issue = (
            f"; issue={connector_coverage.issue}" if connector_coverage.issue is not None else ""
        )
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail=(
                "Connector inventory and pin mapping must be source-reviewed before "
                "pin-relationship coverage can pass; "
                f"connector coverage status={connector_coverage.status}{issue}; {source_identity}"
            ),
        )

    connector_pins = _reviewed_connector_pins(connector_coverage)
    if connector_pins is None:
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail=(
                "Complete connector coverage contains an entry without a complete disposition; "
                f"{source_identity}"
            ),
        )

    rule_pins = {pin.casefold() for rule in spec.rules for pin in rule.pins}
    exceptions = {pin.casefold() for pin in spec.connector_pin_review_exceptions}
    connector_pin_keys = {pin.casefold() for pin in connector_pins}
    missing = tuple(
        sorted(
            (pin for pin in connector_pins if pin.casefold() not in rule_pins | exceptions),
            key=lambda value: (value.casefold(), value),
        )
    )
    stale_exceptions = tuple(
        sorted(
            (
                pin
                for pin in spec.connector_pin_review_exceptions
                if pin.casefold() not in connector_pin_keys
            ),
            key=lambda value: (value.casefold(), value),
        )
    )
    if missing or stale_exceptions:
        return ElectricalCheck(
            id="pin-connectivity/connector-coverage",
            status="FAIL",
            detail=(
                "Every source-reviewed connector pin needs a pin-relationship rule or an exact "
                "reasoned review exception; "
                f"uncovered={list(missing)}; stale exceptions={list(stale_exceptions)}; "
                f"{source_identity}"
            ),
        )

    rule_count = sum(pin.casefold() in rule_pins for pin in connector_pins)
    exception_count = len(connector_pins) - rule_count
    return ElectricalCheck(
        id="pin-connectivity/connector-coverage",
        status="PASS",
        detail=(
            f"All {len(connector_pins)} source-reviewed connector pins have relationship rules "
            f"or reasoned review exceptions ({rule_count} rules, {exception_count} exceptions); "
            f"netlist sha256={connector_coverage.netlist_sha256}; "
            f"{source_identity}"
        ),
    )


def _reviewed_connector_pins(coverage: ConnectorCoverageReport) -> tuple[str, ...] | None:
    pins: list[str] = []
    for entry in coverage.entries:
        if entry.status == "NOT_APPLICABLE":
            continue
        if entry.status != "COVERED":
            return None
        pins.extend(pin.component_pin for pin in entry.mapped_pins)
        pins.extend(f"{entry.reference}.{number}" for number in entry.unlisted_pin_reasons)
    return tuple(sorted(pins, key=lambda value: (value.casefold(), value)))
