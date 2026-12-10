"""Typed source projection for serial TX/RX same-net review findings."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .serial_participants import SerialSignalRole, serial_function_role_and_channel

SERIAL_TX_RX_SAME_NET_RULE_ID: DesignLintRuleId = "bus.serial_tx_rx_same_net"


def serial_tx_rx_channel_label(channel: str) -> str:
    """Format a channel recognized by the serial function classifier."""
    if re.fullmatch(r"(?:uart|usart)\d*", channel) is not None:
        return channel.upper()
    if channel == "default":
        return "TX/RX"
    if (match := re.fullmatch(r"index(\d+)", channel)) is not None:
        return f"serial channel {match.group(1)}"
    raise ValueError("Serial channel labels require a recognized UART/USART channel")


@dataclass(frozen=True, slots=True)
class SerialTxRxEndpoint:
    """One exact native serial endpoint selected by the same-net scan."""

    pin: str
    function: str


def _assignments(observed: NetlistContract, pin: str) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                net
                for net, pins in observed.nets.items()
                if any(current_pin.casefold() == pin.casefold() for current_pin in pins)
            },
            key=lambda item: (item.casefold(), item),
        )
    )


@dataclass(frozen=True, slots=True)
class SerialTxRxSameNetFindingEvidence:
    """A unique fitted serial TX/RX pair and the netlist that supplied it."""

    observed: NetlistContract
    reference: str
    channel: str
    tx: SerialTxRxEndpoint
    rx: SerialTxRxEndpoint
    net: str

    def __post_init__(self) -> None:
        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.reference.casefold()
        )
        if len(references) != 1 or references[0] != self.reference:
            raise ValueError("Serial TX/RX evidence requires one current component reference")
        if self.reference.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("Serial TX/RX evidence requires a fitted component")

        endpoints: dict[SerialSignalRole, list[tuple[SerialTxRxEndpoint, str]]] = {
            "tx": [],
            "rx": [],
        }
        for pin, function in self.observed.pin_functions.items():
            pin_reference, separator, _number = pin.rpartition(".")
            if not separator or pin_reference.casefold() != self.reference.casefold():
                continue
            identity = serial_function_role_and_channel(function)
            if identity is None or identity[1] != self.channel:
                continue
            assigned_nets = _assignments(self.observed, pin)
            if len(assigned_nets) == 1:
                role, _channel = identity
                endpoints[role].append((SerialTxRxEndpoint(pin, function), assigned_nets[0]))

        if len(endpoints["tx"]) != 1 or len(endpoints["rx"]) != 1:
            raise ValueError("Serial TX/RX evidence requires one current assigned pin per role")
        current_tx, tx_net = endpoints["tx"][0]
        current_rx, rx_net = endpoints["rx"][0]
        if current_tx != self.tx or current_rx != self.rx:
            raise ValueError("Serial TX/RX endpoints must match the current native functions")
        if tx_net != self.net or rx_net != self.net:
            raise ValueError("Serial TX/RX net must match both current native assignments")


def project_serial_tx_rx_same_net_evidence(
    source: SerialTxRxSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed endpoint pair into the established report fields."""
    return CandidateEvidenceProjection(
        rule_id=SERIAL_TX_RX_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "channel": (serial_tx_rx_channel_label(source.channel),),
            "tx_pin": (source.tx.pin,),
            "rx_pin": (source.rx.pin,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class SerialTxRxSameNetCandidate(Candidate):
    """Review candidate whose public evidence is projected from one source pair."""

    source_evidence: SerialTxRxSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SerialTxRxSameNetFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> SerialTxRxSameNetCandidate:
        projection = project_serial_tx_rx_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_serial_tx_rx_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Serial TX/RX fields must match their typed source projection")
