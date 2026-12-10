"""Typed source evidence for serial TX/RX same-net review candidates."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .serial_participants import serial_function_role_and_channel

SERIAL_TX_RX_SAME_NET_RULE_ID: DesignLintRuleId = "bus.serial_tx_rx_same_net"


def serial_channel_label(channel: str) -> str:
    """Format the existing report label for one recognized serial channel."""
    if channel.startswith(("uart", "usart")):
        return channel.upper()
    if channel == "default":
        return "TX/RX"
    return f"serial channel {channel.removeprefix('index')}"


@dataclass(frozen=True, slots=True)
class SerialTxRxSameNetFindingEvidence:
    """One fitted component's exact native TX/RX assignments on a shared net."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    reference: str
    channel: str
    tx_pin: str
    tx_function: str
    tx_net: str
    rx_pin: str
    rx_function: str
    rx_net: str

    def __post_init__(self) -> None:
        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.reference.casefold()
        )
        if references != (self.reference,):
            raise ValueError("Serial same-net evidence requires one current component identity")
        if self.reference.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("Serial same-net evidence requires a fitted component")

        inventories = tuple(
            numbers
            for reference, numbers in self.observed.component_pin_numbers.items()
            if reference.casefold() == self.reference.casefold()
        )
        if len(inventories) != 1 or not inventories[0]:
            raise ValueError("Serial same-net evidence requires one native pin inventory")
        inventory = {str(number).casefold() for number in inventories[0]}
        assignments = netlist_pin_net_index(self.observed)
        assigned_roles: dict[str, set[tuple[str, str, str]]] = {"tx": set(), "rx": set()}
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            if (
                not separator
                or reference.casefold() != self.reference.casefold()
                or number.casefold() not in inventory
            ):
                continue
            identity = serial_function_role_and_channel(function)
            if identity is None or identity[1] != self.channel:
                continue
            pin_nets = assignments.get(pin.casefold(), frozenset())
            if len(pin_nets) == 1:
                assigned_roles[identity[0]].add((pin, function, next(iter(pin_nets))))

        if assigned_roles["tx"] != {(self.tx_pin, self.tx_function, self.tx_net)}:
            raise ValueError("Serial TX evidence must match one current native role and assignment")
        if assigned_roles["rx"] != {(self.rx_pin, self.rx_function, self.rx_net)}:
            raise ValueError("Serial RX evidence must match one current native role and assignment")
        if self.tx_net.casefold() != self.rx_net.casefold():
            raise ValueError("Serial TX/RX evidence requires a shared native net")

    @property
    def channel_label(self) -> str:
        """Return the same channel wording used by the existing candidate."""
        return serial_channel_label(self.channel)


def project_serial_same_net_evidence(
    source: SerialTxRxSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed native pair into the established report fields."""
    return CandidateEvidenceProjection(
        rule_id=SERIAL_TX_RX_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "channel": (source.channel_label,),
            "tx_pin": (source.tx_pin,),
            "rx_pin": (source.rx_pin,),
            "net": (source.tx_net,),
        },
    )


@dataclass(frozen=True, slots=True)
class SerialSameNetCandidate(Candidate):
    """Serial TX/RX review finding retaining its typed native source."""

    source_evidence: SerialTxRxSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SerialTxRxSameNetFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> SerialSameNetCandidate:
        projection = project_serial_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_serial_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Serial same-net candidate must match its typed source projection")
