"""Typed source evidence for USB 2.0 D+/D- same-net review candidates."""

from __future__ import annotations

from dataclasses import dataclass, field

from .bus_signal_pairs import usb_data_function_identity
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .usb_peer_endpoint_analysis import IC_REFERENCE

USB_DATA_SAME_NET_RULE_ID: DesignLintRuleId = "bus.usb_dp_dm_same_net"


def usb_data_pin_electrical_type(observed: NetlistContract, pin: str) -> str:
    return {
        current_pin.casefold(): value.strip().casefold()
        for current_pin, value in observed.pin_electrical_types.items()
    }.get(pin.casefold(), "unknown")


@dataclass(frozen=True, slots=True)
class UsbDataSameNetFindingEvidence:
    """One recognized USB data pair bound to its exact normalized netlist."""

    observed: NetlistContract
    reference: str
    port_group: str | None
    positive_pin: str
    negative_pin: str
    net: str
    _source_netlist_json: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_source_netlist_json", self.observed.model_dump_json())
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject source mutation after this finding evidence was captured."""
        if self.observed.model_dump_json() != self._source_netlist_json:
            raise ValueError("USB data same-net evidence is stale against its source netlist")

        fitted_references = {
            reference.casefold(): reference
            for reference in self.observed.components
            if IC_REFERENCE.fullmatch(reference)
        }
        if fitted_references.get(self.reference.casefold()) != self.reference:
            raise ValueError("USB data same-net evidence requires one current component identity")
        if not IC_REFERENCE.fullmatch(self.reference):
            raise ValueError("USB data same-net evidence requires an IC reference")
        if self.reference.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("USB data same-net evidence requires a fitted component")

        inventories = {
            reference.casefold(): {number.casefold() for number in numbers}
            for reference, numbers in self.observed.component_pin_numbers.items()
        }
        inventory = inventories.get(self.reference.casefold(), set())
        if not inventory:
            raise ValueError("USB data same-net evidence requires a complete pin inventory")
        inventory_numbers = {number.casefold() for number in inventory}

        role_pins: dict[str, list[str]] = {"positive": [], "negative": []}
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            if not separator or reference.casefold() != self.reference.casefold():
                continue
            identity = usb_data_function_identity(function)
            if identity is None:
                continue
            if number.casefold() not in inventory_numbers:
                raise ValueError("USB data function pins must remain in the native inventory")
            port_group, side = identity
            if port_group == self.port_group:
                role_pins[side].append(f"{self.reference}.{number}")

        if len(role_pins["positive"]) != 1 or len(role_pins["negative"]) != 1:
            raise ValueError("USB data same-net evidence requires one current D+/D- pair")
        if (role_pins["positive"][0], role_pins["negative"][0]) != (
            self.positive_pin,
            self.negative_pin,
        ):
            raise ValueError("USB data pins must match their current native function roles")

        assignments = netlist_pin_net_index(self.observed)
        positive_nets = assignments.get(self.positive_pin.casefold(), frozenset())
        negative_nets = assignments.get(self.negative_pin.casefold(), frozenset())
        if len(positive_nets) != 1 or positive_nets != negative_nets:
            raise ValueError("USB data pair must retain one exact shared net assignment")
        if next(iter(positive_nets)) != self.net:
            raise ValueError("USB data shared net must match the source assignment spelling")
        if (
            usb_data_pin_electrical_type(self.observed, self.positive_pin)
            == usb_data_pin_electrical_type(self.observed, self.negative_pin)
            == "output"
        ):
            raise ValueError("Two native USB data outputs are left to ERC")


def project_usb_data_same_net_evidence(
    source: UsbDataSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project current source facts into the established USB review fields."""
    source.validate_current_source()
    return CandidateEvidenceProjection(
        rule_id=USB_DATA_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "USB_port_group": ("unindexed" if source.port_group is None else source.port_group,),
            "D+_pin": (source.positive_pin,),
            "D-_pin": (source.negative_pin,),
            "D+_electrical_type": (
                usb_data_pin_electrical_type(source.observed, source.positive_pin),
            ),
            "D-_electrical_type": (
                usb_data_pin_electrical_type(source.observed, source.negative_pin),
            ),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbDataSameNetCandidate(Candidate):
    """USB same-net candidate retaining the exact source evidence it reports."""

    source_evidence: UsbDataSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbDataSameNetFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbDataSameNetCandidate:
        projection = project_usb_data_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_data_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB data same-net fields must match their source projection")
