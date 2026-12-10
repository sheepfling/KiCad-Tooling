"""Admit contract-derived peer contexts against the current contract source."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from .design_lint_peer_evaluation import PeerDesignLintScanInputs
from .electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
    electrical_contract_source_matches,
)
from .spi_participants import SpiRosterContext
from .usb_c_ports import UsbCPortRosterContext, UsbCPortRosterSourceIdentity


@dataclass(frozen=True, slots=True)
class ElectricalContractPeerContextBindingRequest:
    """Current contract identity and its protocol-specific authored contexts."""

    current_source: ElectricalContractSourceIdentity | None
    spi_roster: SpiRosterContext | None = None
    usb_c_port_roster: UsbCPortRosterContext | None = None
    peer_scan_inputs: PeerDesignLintScanInputs = field(default_factory=PeerDesignLintScanInputs)


@dataclass(frozen=True, slots=True)
class ElectricalContractPeerContextBinding:
    """Admitted peer contexts plus source issues retained for the final report."""

    spi_roster: SpiRosterContext | None
    usb_c_port_roster: UsbCPortRosterContext | None
    peer_scan_inputs: PeerDesignLintScanInputs
    issues: tuple[str, ...] = ()


def _context_issue(
    name: str,
    state: str,
    has_analysis: bool,
    source_identity: ElectricalContractSourceIdentity | UsbCPortRosterSourceIdentity | None,
    current_source: ElectricalContractSourceIdentity | None,
) -> str | None:
    carries_identity = source_identity is not None
    carries_authored_state = state != "not_configured" or has_analysis
    if not carries_identity and not carries_authored_state:
        return None
    if source_identity is not None and electrical_contract_source_matches(
        source_identity.path,
        source_identity.sha256,
        current_source,
    ):
        return None
    observed_path = "<unbound>" if source_identity is None else source_identity.path
    observed_sha256 = "<unbound>" if source_identity is None else source_identity.sha256
    current_path = "<unavailable>" if current_source is None else current_source.path
    current_sha256 = "<unavailable>" if current_source is None else current_source.sha256
    return (
        f"{name} peer context is not bound to the current electrical-contract source; "
        f"its authored map was withheld (observed path={observed_path!r}, "
        f"sha256={observed_sha256!r}; current path={current_path!r}, "
        f"sha256={current_sha256!r}) and must be reloaded."
    )


def bind_electrical_contract_peer_contexts(
    request: ElectricalContractPeerContextBindingRequest,
) -> ElectricalContractPeerContextBinding:
    """Withhold stale maps while keeping their review prompts and source receipts."""
    issues: list[str] = []
    spi_roster = request.spi_roster
    if spi_roster is not None:
        issue = _context_issue(
            "SPI roster",
            spi_roster.state,
            spi_roster.analysis is not None,
            spi_roster.source_identity,
            request.current_source,
        )
        if issue is not None:
            issues.append(issue)
            spi_roster = replace(spi_roster, state="pending", analysis=None)

    usb_c_port_roster = request.usb_c_port_roster
    if usb_c_port_roster is not None:
        source = usb_c_port_roster.source
        issue = _context_issue(
            "USB-C port roster",
            usb_c_port_roster.state,
            usb_c_port_roster.analysis is not None,
            source,
            request.current_source,
        )
        if issue is not None:
            issues.append(issue)
            usb_c_port_roster = replace(usb_c_port_roster, state="pending", analysis=None)

    peer_scan_inputs = request.peer_scan_inputs
    serial_roster = peer_scan_inputs.serial_peer_roster
    if serial_roster is not None:
        issue = _context_issue(
            "Serial peer roster",
            serial_roster.state,
            serial_roster.analysis is not None,
            serial_roster.source_identity,
            request.current_source,
        )
        if issue is not None:
            issues.append(issue)
            serial_roster = replace(serial_roster, state="pending", analysis=None)

    voltage_context = peer_scan_inputs.digital_peer_voltage_context
    if voltage_context is not None:
        issue = _context_issue(
            "Digital-peer voltage",
            voltage_context.state,
            voltage_context.analysis is not None,
            voltage_context.source_identity,
            request.current_source,
        )
        if issue is not None:
            issues.append(issue)
            voltage_context = replace(voltage_context, state="pending", analysis=None)

    rs485_context = peer_scan_inputs.rs485_peer_reference_context
    if rs485_context is not None:
        issue = _context_issue(
            "RS-485 peer-reference",
            rs485_context.state,
            rs485_context.analysis is not None,
            rs485_context.source_identity,
            request.current_source,
        )
        if issue is not None:
            issues.append(issue)
            rs485_context = replace(rs485_context, state="pending", analysis=None)

    return ElectricalContractPeerContextBinding(
        spi_roster=spi_roster,
        usb_c_port_roster=usb_c_port_roster,
        peer_scan_inputs=replace(
            peer_scan_inputs,
            digital_peer_voltage_context=voltage_context,
            serial_peer_roster=serial_roster,
            rs485_peer_reference_context=rs485_context,
        ),
        issues=tuple(issues),
    )
