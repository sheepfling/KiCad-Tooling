"""Typed source evidence for RS-485 driver/receiver same-net findings."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity, rs485_data_pin_role

RS485_DATA_SAME_NET_RULE_ID: DesignLintRuleId = "bus.rs485_data_input_output_same_net"


@dataclass(frozen=True, slots=True)
class Rs485DataEndpoint:
    """One native RS-485 driver-input or receiver-output pin."""

    pin: str
    function: str
    electrical_type: str


@dataclass(frozen=True, slots=True)
class Rs485DataSameNetEvidence:
    """A fitted RS-485 transceiver's exact D/R pair on one assigned net."""

    observed: NetlistContract
    reference: str
    driver_input: Rs485DataEndpoint
    receiver_output: Rs485DataEndpoint
    net: str
    identity_basis: str

    def __post_init__(self) -> None:
        references = {reference.casefold(): reference for reference in self.observed.components}
        reference = references.get(self.reference.casefold())
        if reference is None or reference != self.reference:
            raise ValueError("RS-485 D/R evidence requires one current IC reference")
        if not is_integrated_circuit_reference(reference):
            raise ValueError("RS-485 D/R evidence requires an integrated-circuit reference")
        if reference.casefold() in {item.casefold() for item in self.observed.dnp_components}:
            raise ValueError("RS-485 D/R evidence requires a fitted component")

        identity = explicit_rs485_transceiver_identity(self.observed, reference)
        if identity is None or identity != self.identity_basis:
            raise ValueError("RS-485 D/R identity must match current native identity evidence")

        inventory = lookup_unique_casefold(self.observed.component_pin_numbers, reference)
        if inventory is None:
            raise ValueError("RS-485 D/R evidence requires a native pin inventory")
        known_numbers = {number.casefold() for number in inventory}

        electrical_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        roles: dict[str, list[Rs485DataEndpoint]] = {}
        for pin, function in self.observed.pin_functions.items():
            pin_reference, separator, number = pin.rpartition(".")
            role = rs485_data_pin_role(function)
            if (
                separator
                and number
                and pin_reference.casefold() == reference.casefold()
                and role is not None
            ):
                roles.setdefault(role, []).append(
                    Rs485DataEndpoint(
                        pin, function, electrical_types.get(pin.casefold(), "unknown")
                    )
                )
        if roles.get("tx") != [self.driver_input] or roles.get("rx") != [self.receiver_output]:
            raise ValueError("RS-485 D/R endpoints must match the unique current native roles")

        endpoints = (self.driver_input, self.receiver_output)
        assignments_by_pin = netlist_pin_net_index(self.observed)
        for endpoint in endpoints:
            pin_reference, separator, number = endpoint.pin.rpartition(".")
            if (
                not separator
                or pin_reference.casefold() != reference.casefold()
                or number.casefold() not in known_numbers
            ):
                raise ValueError("RS-485 D/R endpoints must belong to the native pin inventory")
            if endpoint.electrical_type != electrical_types.get(endpoint.pin.casefold(), "unknown"):
                raise ValueError("RS-485 D/R electrical type must match current native evidence")
            if assignments_by_pin.get(endpoint.pin.casefold(), set()) != {self.net}:
                raise ValueError("RS-485 D/R net must match both exact unique assignments")

        if self.driver_input.electrical_type == self.receiver_output.electrical_type == "output":
            raise ValueError("Two native RS-485 outputs are excluded from this finding")


def project_rs485_data_same_net_evidence(
    source: Rs485DataSameNetEvidence,
) -> CandidateEvidenceProjection:
    """Project the current D/R pair into its established report evidence."""
    return CandidateEvidenceProjection(
        rule_id=RS485_DATA_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "driver_input_pin": (source.driver_input.pin,),
            "driver_input_function": (source.driver_input.function,),
            "driver_input_electrical_type": (source.driver_input.electrical_type,),
            "receiver_output_pin": (source.receiver_output.pin,),
            "receiver_output_function": (source.receiver_output.function,),
            "receiver_output_electrical_type": (source.receiver_output.electrical_type,),
            "net": (source.net,),
            "identity_basis": (source.identity_basis,),
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485DataSameNetCandidate(Candidate):
    """Candidate whose report fields are projected from its retained source."""

    source_evidence: Rs485DataSameNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485DataSameNetEvidence,
        *,
        subject: str,
        message: str,
    ) -> Rs485DataSameNetCandidate:
        projection = project_rs485_data_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_data_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("RS-485 D/R fields must match their typed source projection")
