"""Typed source evidence for USB 2.0 data pins assigned to one net."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_pairs import usb_data_function_identity
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .design_lint_usb_data_polarity_candidate_evidence import (
    UsbDataPolaritySide,
    usb_data_polarity_side,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .usb_peer_endpoint_analysis import IC_REFERENCE

USB_DATA_SAME_NET_RULE_ID: DesignLintRuleId = "bus.usb_dp_dm_same_net"


@dataclass(frozen=True, slots=True)
class UsbDataSameNetFindingEvidence:
    """Keep one USB D+/D- same-net observation bound to its native source."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    component: str
    port_group: str | None
    positive_pin: str
    positive_function: str
    positive_electrical_type: str
    negative_pin: str
    negative_function: str
    negative_electrical_type: str
    net: str

    def __post_init__(self) -> None:
        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.component.casefold()
        )
        if references != (self.component,) or IC_REFERENCE.fullmatch(self.component) is None:
            raise ValueError("USB same-net evidence requires one current integrated circuit")
        if self.component.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("USB same-net evidence requires a fitted component")

        inventories = tuple(
            (reference, numbers)
            for reference, numbers in self.observed.component_pin_numbers.items()
            if reference.casefold() == self.component.casefold()
        )
        if len(inventories) != 1 or inventories[0][0] != self.component:
            raise ValueError("USB same-net evidence requires one current pin inventory")
        inventory = {str(number).casefold() for number in inventories[0][1]}
        if not inventory:
            raise ValueError("USB same-net evidence requires a non-empty pin inventory")

        roles: dict[tuple[str | None, UsbDataPolaritySide], list[tuple[str, str]]] = {}
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            if not separator or reference.casefold() != self.component.casefold():
                continue
            identity = usb_data_function_identity(function)
            if identity is None:
                continue
            port_group, side_value = identity
            side = usb_data_polarity_side(side_value)
            if number.casefold() not in inventory:
                raise ValueError("USB data-function pin must belong to the native inventory")
            roles.setdefault((port_group, side), []).append(
                (f"{self.component}.{number}", function)
            )

        if roles.get((self.port_group, "positive")) != [
            (self.positive_pin, self.positive_function)
        ] or roles.get((self.port_group, "negative")) != [
            (self.negative_pin, self.negative_function)
        ]:
            raise ValueError("USB same-net evidence requires one current D+/D- role per port")
        if usb_data_function_identity(self.positive_function) != (
            self.port_group,
            "positive",
        ) or usb_data_function_identity(self.negative_function) != (
            self.port_group,
            "negative",
        ):
            raise ValueError("USB same-net functions must match their selected port roles")

        assignments = netlist_pin_net_index(self.observed)
        for pin in (self.positive_pin, self.negative_pin):
            assigned_nets = assignments.get(pin.casefold(), frozenset())
            if len(assigned_nets) != 1 or self.net not in assigned_nets:
                raise ValueError("USB same-net pins must retain one exact native net assignment")

        electrical_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if (
            electrical_types.get(self.positive_pin.casefold(), "unknown")
            != self.positive_electrical_type
            or electrical_types.get(self.negative_pin.casefold(), "unknown")
            != self.negative_electrical_type
        ):
            raise ValueError("USB same-net electrical types must match current native pins")
        if self.positive_electrical_type == self.negative_electrical_type == "output":
            raise ValueError("Two native USB data outputs are left to ERC")

    @property
    def port_label(self) -> str:
        return "unindexed" if self.port_group is None else self.port_group

    @property
    def subject(self) -> str:
        return f"{self.component}: USB data port {self.port_label} D+/D- pins share {self.net}"

    @property
    def message(self) -> str:
        return (
            f"The explicit USB 2.0 D+ pin {self.positive_pin} and D- pin {self.negative_pin} "
            f"on {self.component} share one schematic net ({self.net}). Review whether this "
            "is intentional. Function names are clues only; this check does not prove the part "
            "implements USB or establish the intended topology."
        )


def project_usb_data_same_net_evidence(
    source: UsbDataSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed source pair into the established report evidence."""
    return CandidateEvidenceProjection(
        rule_id=USB_DATA_SAME_NET_RULE_ID,
        evidence={
            "component": (source.component,),
            "USB_port_group": (source.port_label,),
            "D+_pin": (source.positive_pin,),
            "D-_pin": (source.negative_pin,),
            "D+_electrical_type": (source.positive_electrical_type,),
            "D-_electrical_type": (source.negative_electrical_type,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbDataSameNetCandidate(Candidate):
    """Candidate whose report fields remain bound to the observed netlist."""

    source_evidence: UsbDataSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbDataSameNetFindingEvidence,
    ) -> UsbDataSameNetCandidate:
        projection = project_usb_data_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_data_same_net_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("USB same-net fields must match their typed source projection")
