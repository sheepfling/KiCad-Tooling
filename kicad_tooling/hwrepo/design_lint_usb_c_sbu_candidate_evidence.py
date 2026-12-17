"""Typed source records and report projections for USB-C SBU review rules."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .bus_signal_roles import usb_c_sbu_role
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index

USB_C_SBU_UNCONNECTED_RULE: DesignLintRuleId = "bus.usb_c_sbu_unconnected_pin"
USB_C_SBU_SAME_NET_RULE: DesignLintRuleId = "bus.usb_c_sbu_same_net"
_CONTROLLER_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class UsbCSbuPinEvidence:
    """One exported native pin-function observation."""

    pin: str
    function: str


@dataclass(frozen=True, slots=True)
class UnconnectedUsbCSbuPin:
    """One open SBU pin beside its uniquely assigned native peer."""

    pin: str
    function: str
    paired_pin: str
    paired_function: str
    paired_net: str


def _component_pin_inventory(observed: NetlistContract) -> dict[str, set[str]]:
    return {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }


def _current_sbu_roles(
    observed: NetlistContract,
    reference: str,
) -> tuple[dict[str, list[UsbCSbuPinEvidence]], bool]:
    inventory = _component_pin_inventory(observed)
    roles: dict[str, list[UsbCSbuPinEvidence]] = {}
    invalid_inventory = False
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, number = pin.rpartition(".")
        if not separator or pin_reference.casefold() != reference.casefold():
            continue
        role = usb_c_sbu_role(function)
        if role is None:
            continue
        if number.casefold() not in inventory.get(reference.casefold(), set()):
            invalid_inventory = True
            continue
        roles.setdefault(role, []).append(UsbCSbuPinEvidence(pin=pin, function=function))
    return roles, invalid_inventory


def _require_fitted_component(observed: NetlistContract, reference: str) -> None:
    if reference.casefold() not in {item.casefold() for item in observed.components}:
        raise ValueError("USB-C SBU evidence requires a current fitted controller")
    if reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        raise ValueError("USB-C SBU evidence cannot use a DNP controller")


def _require_current_pin_function(observed: NetlistContract, pin: UsbCSbuPinEvidence) -> None:
    if observed.pin_functions.get(pin.pin) != pin.function:
        raise ValueError("USB-C SBU pin function must match the retained native netlist")
    reference, separator, number = pin.pin.rpartition(".")
    if not separator:
        raise ValueError("USB-C SBU pin must have a native reference and number")
    inventory = _component_pin_inventory(observed)
    if number.casefold() not in inventory.get(reference.casefold(), set()):
        raise ValueError("USB-C SBU pin must match the retained native inventory")


@dataclass(frozen=True, slots=True)
class UsbCSbuUnconnectedPinEvidence:
    """Exact netlist and scanner record behind one asymmetric SBU prompt."""

    observed: NetlistContract
    finding: UnconnectedUsbCSbuPin

    def __post_init__(self) -> None:
        finding = self.finding
        _require_current_pin_function(
            self.observed,
            UsbCSbuPinEvidence(pin=finding.pin, function=finding.function),
        )
        _require_current_pin_function(
            self.observed,
            UsbCSbuPinEvidence(pin=finding.paired_pin, function=finding.paired_function),
        )
        reference = finding.pin.rpartition(".")[0]
        _require_fitted_component(self.observed, reference)
        pin_role = usb_c_sbu_role(finding.function)
        paired_role = usb_c_sbu_role(finding.paired_function)
        if {pin_role, paired_role} != {"SBU1", "SBU2"}:
            raise ValueError("USB-C SBU source must retain the complementary SBU roles")
        roles, invalid_inventory = _current_sbu_roles(self.observed, reference)
        if invalid_inventory:
            raise ValueError("USB-C SBU source contains a role outside the native pin inventory")
        if len(roles.get("SBU1", ())) != 1 or len(roles.get("SBU2", ())) != 1:
            raise ValueError("USB-C SBU source requires one current role pair")
        current_roles = {item.pin: item.function for items in roles.values() for item in items}
        if (
            current_roles.get(finding.pin) != finding.function
            or current_roles.get(finding.paired_pin) != finding.paired_function
        ):
            raise ValueError("USB-C SBU source must match the current role pair")
        assignments = netlist_pin_net_index(self.observed)
        if assignments.get(finding.pin.casefold(), frozenset()):
            raise ValueError("USB-C SBU open pin must have no current net assignment")
        if finding.paired_pin.casefold() in native_open_pins(self.observed):
            raise ValueError("USB-C SBU paired pin cannot be explicitly unconnected")
        if assignments.get(finding.paired_pin.casefold(), frozenset()) != {finding.paired_net}:
            raise ValueError("USB-C SBU paired net must match its current assignment")


@dataclass(frozen=True, slots=True)
class UsbCSbuSameNetEvidence:
    """Exact controller pins and net behind a shared-SBU review prompt."""

    observed: NetlistContract
    component: str
    sbu1: UsbCSbuPinEvidence
    sbu2: UsbCSbuPinEvidence
    net: str

    def __post_init__(self) -> None:
        if not _CONTROLLER_REFERENCE.fullmatch(self.component):
            raise ValueError("USB-C SBU same-net evidence requires a U/IC controller")
        _require_fitted_component(self.observed, self.component)
        _require_current_pin_function(self.observed, self.sbu1)
        _require_current_pin_function(self.observed, self.sbu2)
        if (
            self.sbu1.pin.rpartition(".")[0].casefold() != self.component.casefold()
            or self.sbu2.pin.rpartition(".")[0].casefold() != self.component.casefold()
        ):
            raise ValueError("USB-C SBU pair must belong to its retained controller")
        if usb_c_sbu_role(self.sbu1.function) != "SBU1":
            raise ValueError("USB-C SBU1 evidence must retain the SBU1 function")
        if usb_c_sbu_role(self.sbu2.function) != "SBU2":
            raise ValueError("USB-C SBU2 evidence must retain the SBU2 function")
        roles, invalid_inventory = _current_sbu_roles(self.observed, self.component)
        if invalid_inventory or len(roles.get("SBU1", ())) != 1 or len(roles.get("SBU2", ())) != 1:
            raise ValueError("USB-C SBU evidence requires one complete current role pair")
        if roles["SBU1"][0] != self.sbu1 or roles["SBU2"][0] != self.sbu2:
            raise ValueError("USB-C SBU evidence must retain the current role pair")
        if {self.sbu1.pin.casefold(), self.sbu2.pin.casefold()} & native_open_pins(self.observed):
            raise ValueError("USB-C SBU endpoints cannot be explicitly unconnected")
        assignments = netlist_pin_net_index(self.observed)
        sbu1_nets = assignments.get(self.sbu1.pin.casefold(), frozenset())
        sbu2_nets = assignments.get(self.sbu2.pin.casefold(), frozenset())
        if sbu1_nets != {self.net} or sbu2_nets != {self.net}:
            raise ValueError("USB-C SBU net must match both current assignments")
        pin_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if (
            pin_types.get(self.sbu1.pin.casefold())
            == pin_types.get(self.sbu2.pin.casefold())
            == "output"
        ):
            raise ValueError("Two native output pins are excluded from the USB-C SBU finding")


def project_usb_c_sbu_unconnected_evidence(
    source: UsbCSbuUnconnectedPinEvidence,
) -> CandidateEvidenceProjection:
    finding = source.finding
    return CandidateEvidenceProjection(
        rule_id=USB_C_SBU_UNCONNECTED_RULE,
        evidence={
            finding.pin: (),
            "function": (finding.function,),
            "usb_c_sbu_role": (finding.function,),
            "paired_pin": (finding.paired_pin,),
            "paired_function": (finding.paired_function,),
            "paired_net": (finding.paired_net,),
        },
    )


def project_usb_c_sbu_same_net_evidence(
    source: UsbCSbuSameNetEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=USB_C_SBU_SAME_NET_RULE,
        evidence={
            "component": (source.component,),
            "SBU1_pin": (source.sbu1.pin,),
            "SBU1_function": (source.sbu1.function,),
            "SBU2_pin": (source.sbu2.pin,),
            "SBU2_function": (source.sbu2.function,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCSbuUnconnectedPinCandidate(Candidate):
    """SBU open-pin finding retaining its validated source netlist."""

    source_evidence: UsbCSbuUnconnectedPinEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCSbuUnconnectedPinEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCSbuUnconnectedPinCandidate:
        projection = project_usb_c_sbu_unconnected_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_sbu_unconnected_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB-C SBU open-pin fields must match their typed source")


@dataclass(frozen=True, slots=True)
class UsbCSbuSameNetCandidate(Candidate):
    """Shared-SBU finding retaining its validated source netlist."""

    source_evidence: UsbCSbuSameNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCSbuSameNetEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCSbuSameNetCandidate:
        projection = project_usb_c_sbu_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_sbu_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB-C SBU same-net fields must match their typed source")
