"""Typed source evidence for crossed USB-C CC endpoint pairs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .bus_signal_roles import usb_c_cc_role
from .casefold_mapping_lookup import lookup_unique_casefold
from .component_references import is_integrated_circuit_reference
from .connector_identity import connector_candidate_references
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index

USB_C_CC_ENDPOINT_CROSSED_RULE_ID: DesignLintRuleId = "bus.usb_c_cc_endpoint_crossed"
_EndpointKind = Literal["connector", "controller"]


@dataclass(frozen=True, slots=True)
class UsbCcEndpointEvidence:
    """One fitted endpoint's current CC1/CC2 pin functions and net assignments."""

    reference: str
    cc1_pin: str
    cc1_function: str
    cc1_net: str
    cc2_pin: str
    cc2_function: str
    cc2_net: str


def _endpoint_evidence(
    observed: NetlistContract,
    reference: str,
    *,
    kind: _EndpointKind,
) -> UsbCcEndpointEvidence:
    components = tuple(
        current for current in observed.components if current.casefold() == reference.casefold()
    )
    if len(components) != 1:
        raise ValueError("USB-C CC endpoint evidence requires one current component")
    current = components[0]
    if current.casefold() in {item.casefold() for item in observed.dnp_components}:
        raise ValueError("USB-C CC endpoint evidence requires a fitted component")
    if kind == "connector":
        connectors = connector_candidate_references(observed)
        if current.casefold() not in {item.casefold() for item in connectors}:
            raise ValueError("USB-C CC connector evidence requires a recognized connector")
    elif not is_integrated_circuit_reference(current):
        raise ValueError("USB-C CC controller evidence requires a U/IC reference")

    roles: dict[str, list[tuple[str, str]]] = {}
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, number = pin.rpartition(".")
        role = usb_c_cc_role(function)
        if (
            separator
            and number
            and pin_reference.casefold() == current.casefold()
            and role is not None
        ):
            roles.setdefault(role, []).append((pin, function))
    cc1_roles, cc2_roles = roles.get("CC1", ()), roles.get("CC2", ())
    if len(cc1_roles) != 1 or len(cc2_roles) != 1:
        raise ValueError("USB-C CC endpoint requires unique current CC1 and CC2 functions")
    cc1_pin, cc1_function = cc1_roles[0]
    cc2_pin, cc2_function = cc2_roles[0]

    inventory = lookup_unique_casefold(observed.component_pin_numbers, current)
    if inventory is None:
        raise ValueError("USB-C CC endpoint requires a unique native pin inventory")
    inventory_numbers = {number.casefold() for number in inventory}
    if any(
        pin.rpartition(".")[2].casefold() not in inventory_numbers for pin in (cc1_pin, cc2_pin)
    ):
        raise ValueError("USB-C CC endpoint pins must match the current native inventory")

    if {cc1_pin.casefold(), cc2_pin.casefold()} & native_open_pins(observed):
        raise ValueError("USB-C CC endpoint pins cannot be explicitly unconnected")
    assignments = netlist_pin_net_index(observed)
    cc1_nets = assignments.get(cc1_pin.casefold(), set())
    cc2_nets = assignments.get(cc2_pin.casefold(), set())
    if len(cc1_nets) != 1 or len(cc2_nets) != 1:
        raise ValueError("USB-C CC endpoint pins require unique current net assignments")
    return UsbCcEndpointEvidence(
        reference=current,
        cc1_pin=cc1_pin,
        cc1_function=cc1_function,
        cc1_net=next(iter(cc1_nets)),
        cc2_pin=cc2_pin,
        cc2_function=cc2_function,
        cc2_net=next(iter(cc2_nets)),
    )


@dataclass(frozen=True, slots=True)
class UsbCcCrossedEndpointEvidence:
    """The exact native source and unique connector/controller CC assignments."""

    observed: NetlistContract
    connector: UsbCcEndpointEvidence
    controller: UsbCcEndpointEvidence

    def __post_init__(self) -> None:
        if self.connector.reference.casefold() == self.controller.reference.casefold():
            raise ValueError("USB-C CC endpoints must be distinct components")
        if self.connector != _endpoint_evidence(
            self.observed, self.connector.reference, kind="connector"
        ):
            raise ValueError("USB-C connector evidence must match its current native source")
        if self.controller != _endpoint_evidence(
            self.observed, self.controller.reference, kind="controller"
        ):
            raise ValueError("USB-C controller evidence must match its current native source")
        if self.connector.cc1_net == self.connector.cc2_net:
            raise ValueError("USB-C CC endpoint nets must be distinct")
        if (
            self.connector.cc1_net != self.controller.cc2_net
            or self.connector.cc2_net != self.controller.cc1_net
        ):
            raise ValueError("USB-C CC endpoint assignments must remain crossed")

    @classmethod
    def from_observed(
        cls,
        observed: NetlistContract,
        *,
        connector_reference: str,
        controller_reference: str,
    ) -> UsbCcCrossedEndpointEvidence:
        """Bind selected endpoint identities back to their current native assignments."""
        return cls(
            observed=observed,
            connector=_endpoint_evidence(observed, connector_reference, kind="connector"),
            controller=_endpoint_evidence(observed, controller_reference, kind="controller"),
        )

    @property
    def net_pair(self) -> tuple[str, str]:
        """Return the established case-folded, exact-spelling net order."""
        first, second = sorted(
            (self.connector.cc1_net, self.connector.cc2_net),
            key=lambda net: (net.casefold(), net),
        )
        return first, second


def project_usb_c_cc_crossed_endpoint_evidence(
    source: UsbCcCrossedEndpointEvidence,
) -> CandidateEvidenceProjection:
    """Project retained source endpoints into the existing report fields."""
    return CandidateEvidenceProjection(
        rule_id=USB_C_CC_ENDPOINT_CROSSED_RULE_ID,
        evidence={
            "connector": (source.connector.reference,),
            "controller": (source.controller.reference,),
            "connector_CC1_net": (source.connector.cc1_net,),
            "connector_CC2_net": (source.connector.cc2_net,),
            "controller_CC1_net": (source.controller.cc1_net,),
            "controller_CC2_net": (source.controller.cc2_net,),
            "nets": source.net_pair,
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCcCrossedEndpointCandidate(Candidate):
    """Candidate retaining the selected native USB-C endpoint evidence."""

    source_evidence: UsbCcCrossedEndpointEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCcCrossedEndpointEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCcCrossedEndpointCandidate:
        projection = project_usb_c_cc_crossed_endpoint_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_cc_crossed_endpoint_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB-C CC endpoint fields must match their typed source projection")
