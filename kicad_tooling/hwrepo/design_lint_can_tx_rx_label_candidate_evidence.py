"""Source-bound evidence for CAN TX/RX pin and net-label mismatches."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Literal

from .can_signal_functions import can_signal_role_and_channel
from .casefold_mapping_lookup import lookup_unique_casefold
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index

CAN_TX_RX_LABEL_MISMATCH_RULE_ID: DesignLintRuleId = "bus.can_tx_rx_label_mismatch"
CanSignalRole = Literal["tx", "rx"]


def _pin_assignments(observed: NetlistContract, pin: str) -> AbstractSet[str]:
    return netlist_pin_net_index(observed).get(pin.casefold(), frozenset())


@dataclass(frozen=True, slots=True)
class CanTxRxLabelMismatchEvidence:
    """One fitted native CAN pin whose explicit label implies the opposite role."""

    observed: NetlistContract
    pin: str
    function: str
    pin_role: CanSignalRole
    pin_channel: str
    net: str
    net_role: CanSignalRole
    net_channel: str

    def __post_init__(self) -> None:
        identity = can_signal_role_and_channel(self.function)
        if identity != (self.pin_role, self.pin_channel):
            raise ValueError("CAN label evidence must match its native pin function")
        net_identity = can_signal_role_and_channel(self.net)
        if net_identity != (self.net_role, self.net_channel):
            raise ValueError("CAN label evidence must match its explicit net label")
        if self.pin_role == self.net_role:
            raise ValueError("CAN label evidence requires opposite native and label roles")

        reference, separator, number = self.pin.rpartition(".")
        if not separator or not number or not is_integrated_circuit_reference(reference):
            raise ValueError("CAN label evidence requires a native integrated-circuit pin")
        if lookup_unique_casefold(
            self.observed.components, reference
        ) is None or reference.casefold() in {
            item.casefold() for item in self.observed.dnp_components
        }:
            raise ValueError("CAN label evidence requires one current fitted component")

        if lookup_unique_casefold(self.observed.pin_functions, self.pin) != self.function:
            raise ValueError("CAN label evidence must match one current pin function")

        inventory = lookup_unique_casefold(self.observed.component_pin_numbers, reference)
        if inventory is None or number.casefold() not in {item.casefold() for item in inventory}:
            raise ValueError("CAN label evidence requires a current complete pin inventory")
        if _pin_assignments(self.observed, self.pin) != frozenset((self.net,)):
            raise ValueError("CAN label evidence must match its unique native net assignment")


def project_can_tx_rx_label_mismatch_evidence(
    source: CanTxRxLabelMismatchEvidence,
) -> CandidateEvidenceProjection:
    """Project typed CAN label evidence into the stable candidate fields."""
    return CandidateEvidenceProjection(
        rule_id=CAN_TX_RX_LABEL_MISMATCH_RULE_ID,
        evidence={
            "pin": (source.pin,),
            "pin_function": (source.function,),
            "pin_role": (source.pin_role,),
            "pin_channel": (source.pin_channel,),
            "net": (source.net,),
            "net_role": (source.net_role,),
            "net_channel": (source.net_channel,),
        },
    )


@dataclass(frozen=True, slots=True)
class CanTxRxLabelMismatchCandidate(Candidate):
    """CAN label review finding retaining its current source evidence."""

    source_evidence: CanTxRxLabelMismatchEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: CanTxRxLabelMismatchEvidence,
        *,
        subject: str,
        message: str,
    ) -> CanTxRxLabelMismatchCandidate:
        projection = project_can_tx_rx_label_mismatch_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_can_tx_rx_label_mismatch_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("CAN label candidate fields must match their typed source projection")
