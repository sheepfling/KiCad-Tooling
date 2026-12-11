"""Typed source evidence for RS-485 A/B same-net findings."""

from __future__ import annotations

from dataclasses import dataclass

from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity
from .rs485_line_functions import rs485_bus_line_role

RS485_AB_SAME_NET_RULE_ID: DesignLintRuleId = "bus.rs485_ab_same_net"


@dataclass(frozen=True, slots=True)
class Rs485AbEndpoint:
    """One exact native RS-485 A or B endpoint."""

    pin: str
    function: str


@dataclass(frozen=True, slots=True)
class Rs485AbSameNetEvidence:
    """One current fitted transceiver pair assigned to an exact shared net."""

    observed: NetlistContract
    reference: str
    a: Rs485AbEndpoint
    b: Rs485AbEndpoint
    net: str
    identity_basis: str

    def __post_init__(self) -> None:
        references = {reference.casefold(): reference for reference in self.observed.components}
        reference = references.get(self.reference.casefold())
        if reference is None or reference != self.reference:
            raise ValueError("RS-485 A/B evidence requires one current IC reference")
        if not is_integrated_circuit_reference(reference):
            raise ValueError("RS-485 A/B evidence requires an integrated-circuit reference")
        if reference.casefold() in {item.casefold() for item in self.observed.dnp_components}:
            raise ValueError("RS-485 A/B evidence requires a fitted component")

        identity = explicit_rs485_transceiver_identity(self.observed, reference)
        if identity is None or identity != self.identity_basis:
            raise ValueError("RS-485 A/B identity must match current native identity evidence")

        inventory_by_reference = {
            current_reference.casefold(): {number.casefold() for number in numbers}
            for current_reference, numbers in self.observed.component_pin_numbers.items()
        }
        inventory = inventory_by_reference.get(reference.casefold())
        if inventory is None:
            raise ValueError("RS-485 A/B evidence requires a native pin inventory")

        roles: dict[str, list[Rs485AbEndpoint]] = {}
        for pin, function in self.observed.pin_functions.items():
            pin_reference, separator, number = pin.rpartition(".")
            role = rs485_bus_line_role(function)
            if (
                separator
                and number
                and pin_reference.casefold() == reference.casefold()
                and role is not None
            ):
                roles.setdefault(role, []).append(Rs485AbEndpoint(pin, function))

        if roles.get("a") != [self.a] or roles.get("b") != [self.b]:
            raise ValueError("RS-485 A/B endpoints must match the unique current native roles")
        for endpoint in (self.a, self.b):
            pin_reference, separator, number = endpoint.pin.rpartition(".")
            if (
                not separator
                or pin_reference.casefold() != reference.casefold()
                or number.casefold() not in inventory
            ):
                raise ValueError("RS-485 A/B endpoints must belong to the native pin inventory")

        assignments_by_pin = netlist_pin_net_index(self.observed)
        for endpoint in (self.a, self.b):
            if assignments_by_pin.get(endpoint.pin.casefold(), set()) != {self.net}:
                raise ValueError("RS-485 A/B net must match both exact unique assignments")

        pin_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if pin_types.get(self.a.pin.casefold()) == pin_types.get(self.b.pin.casefold()) == "output":
            raise ValueError("Two native RS-485 outputs are excluded from this finding")


def project_rs485_ab_same_net_evidence(
    source: Rs485AbSameNetEvidence,
) -> CandidateEvidenceProjection:
    """Project the current A/B pair into its established report evidence."""
    return CandidateEvidenceProjection(
        rule_id=RS485_AB_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "A_pin": (source.a.pin,),
            "A_function": (source.a.function,),
            "B_pin": (source.b.pin,),
            "B_function": (source.b.function,),
            "net": (source.net,),
            "identity_basis": (source.identity_basis,),
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485AbSameNetCandidate(Candidate):
    """Candidate whose evidence projection retains its source netlist pair."""

    source_evidence: Rs485AbSameNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485AbSameNetEvidence,
        *,
        subject: str,
        message: str,
    ) -> Rs485AbSameNetCandidate:
        projection = project_rs485_ab_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_ab_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("RS-485 A/B fields must match their typed source projection")
