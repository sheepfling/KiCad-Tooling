"""Connector inventory and external-protection coverage from project contracts."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage_models import ConnectorCoverageReport
from .contracts import repo_path
from .design_lint_policy_models import DesignLintPolicy
from .discovery import ProjectConfig
from .electrical import load_analysis
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .evidence import digest
from .external_protection import (
    ExternalProtectionEvaluationRequest,
)
from .external_protection import (
    evaluate as evaluate_external_protection,
)
from .external_protection import (
    evaluate_request as evaluate_external_protection_request,
)
from .external_protection_models import (
    ExistingProtectionContractScope,
    ExternalProtectionCoverageReport,
    external_protection_map_sha256,
)
from .netlist_contract_models import NetlistContract
from .usb_c_models import (
    UsbCAnalysis,
)


def usb_c_protection_scope(
    root: Path,
    config: ProjectConfig,
    connector_coverage: ConnectorCoverageReport,
) -> ExistingProtectionContractScope:
    """Return connector pins whose protection disposition is owned by USB-C review."""
    if config.electrical is None:
        return ExistingProtectionContractScope()
    path = repo_path(root, config.electrical)
    relative_path = path.relative_to(root).as_posix()
    expected_digest = digest(path)
    contract = load_analysis(root, config)
    if digest(path) != expected_digest:
        raise ValueError("Electrical contract changed during external-protection inspection")
    source = ElectricalContractSourceIdentity(path=relative_path, sha256=expected_digest)
    handled: dict[str, str] = {}
    if contract is None or contract.usb_c is None or contract.usb_c.mode != "required":
        return ExistingProtectionContractScope.from_pin_nets(
            handled,
            electrical_contract_source=source,
        )
    for port in contract.usb_c.ports:
        prefix = f"{port.connector}.".casefold()
        handled[port.cc1.connector_pin] = port.cc1.net
        handled[port.cc2.connector_pin] = port.cc2.net
        handled.update(
            {
                assignment.pin: assignment.net
                for assignment in port.vbus_pins
                if assignment.pin.casefold().startswith(prefix)
            }
        )
        handled.update(
            {pin: port.ground_net for pin in port.ground_pins if pin.casefold().startswith(prefix)}
        )
    handled.update(mapped_usb_c_protection_pins(contract.usb_c, connector_coverage))
    return ExistingProtectionContractScope.from_pin_nets(
        handled,
        electrical_contract_source=source,
    )


def mapped_usb_c_protection_pins(
    analysis: UsbCAnalysis,
    connector_coverage: ConnectorCoverageReport,
) -> dict[str, str]:
    """Map covered connector pins to exact non-reference nets in USB-C protector maps."""
    handled: dict[str, str] = {}
    for port in analysis.ports:
        if port.protection.mode != "required":
            continue
        reference_nets = {port.ground_net, port.vbus_net, port.cc1.net, port.cc2.net}
        protected_signal_nets = {
            assignment.net
            for component in port.protection.components
            for assignment in component.pins
            if assignment.net not in reference_nets
        }
        for connector in connector_coverage.entries:
            if connector.reference.casefold() != port.connector.casefold():
                continue
            if connector.status != "COVERED":
                continue
            for pin in connector.mapped_pins:
                if len(pin.nets) == 1 and pin.nets[0] in protected_signal_nets:
                    handled[pin.component_pin] = pin.nets[0]
    return handled


def external_protection_coverage_from_project(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    observed: NetlistContract,
    connector_coverage: ConnectorCoverageReport,
    netlist_sha256: str | None,
) -> ExternalProtectionCoverageReport:
    """Bind authored protection maps and reused USB-C dispositions to native evidence."""
    has_reviewed_interface_pins = any(
        entry.status == "COVERED" and entry.mapped_pins for entry in connector_coverage.entries
    )
    if policy.external_protection_map is None and not has_reviewed_interface_pins:
        return evaluate_external_protection(None, observed, None, netlist_sha256)
    try:
        scope = usb_c_protection_scope(root, config, connector_coverage)
    except (OSError, ValueError, TypeError) as exc:
        return ExternalProtectionCoverageReport(
            status="BLOCKED",
            authored_map_configured=policy.external_protection_map is not None,
            map_sha256=(
                None
                if policy.external_protection_map is None
                else external_protection_map_sha256(policy.external_protection_map)
            ),
            netlist_sha256=netlist_sha256,
            issue=(
                "Could not inspect the electrical contract for duplicate USB-C protection "
                f"coverage: {exc}"
            ),
        )
    return evaluate_external_protection_request(
        ExternalProtectionEvaluationRequest(
            requirements=policy.external_protection_map,
            observed=observed,
            connector_coverage=connector_coverage,
            netlist_sha256=netlist_sha256,
            existing_contract_scope=scope,
        )
    )
