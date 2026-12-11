"""Typed source evidence for shared Ethernet management clock/data nets."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_pairs import ethernet_management_function_role
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index

ETHERNET_MANAGEMENT_SAME_NET_RULE_ID: DesignLintRuleId = "bus.ethernet_management_same_net"


@dataclass(frozen=True, slots=True)
class EthernetManagementSameNetEvidence:
    """One fitted MDC/MDIO pair and its exact shared native assignment."""

    observed: NetlistContract
    reference: str
    clock_pin: str
    clock_function: str
    data_pin: str
    data_function: str
    net: str
    clock_electrical_type: str | None
    data_electrical_type: str | None

    def __post_init__(self) -> None:
        reference_key = self.reference.casefold()
        references = {reference.casefold(): reference for reference in self.observed.components}
        dnp_references = {reference.casefold() for reference in self.observed.dnp_components}
        if (
            references.get(reference_key) != self.reference
            or reference_key in dnp_references
            or not is_integrated_circuit_reference(self.reference)
        ):
            raise ValueError("Ethernet management evidence must retain one current fitted IC")

        role_pins: dict[str, list[tuple[str, str]]] = {"clock": [], "data": []}
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            role = ethernet_management_function_role(function)
            if separator and number and reference.casefold() == reference_key and role is not None:
                role_pins[role].append((pin, function))
        if role_pins["clock"] != [(self.clock_pin, self.clock_function)] or role_pins["data"] != [
            (self.data_pin, self.data_function)
        ]:
            raise ValueError(
                "Ethernet management roles must match the unique current pin functions"
            )

        inventory = {
            reference.casefold(): {number.casefold() for number in numbers}
            for reference, numbers in self.observed.component_pin_numbers.items()
        }
        if reference_key not in inventory or any(
            pin.rpartition(".")[2].casefold() not in inventory[reference_key]
            for pin in (self.clock_pin, self.data_pin)
        ):
            raise ValueError("Ethernet management evidence requires both pins in current inventory")

        assignments = netlist_pin_net_index(self.observed)
        clock_nets = assignments.get(self.clock_pin.casefold(), set())
        data_nets = assignments.get(self.data_pin.casefold(), set())
        if (
            len(clock_nets) != 1
            or len(data_nets) != 1
            or clock_nets != data_nets
            or next(iter(clock_nets)) != self.net
        ):
            raise ValueError("Ethernet management evidence must match the exact shared assignments")

        pin_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if (
            pin_types.get(self.clock_pin.casefold()) != self.clock_electrical_type
            or pin_types.get(self.data_pin.casefold()) != self.data_electrical_type
        ):
            raise ValueError("Ethernet management electrical types must match the current source")
        if self.clock_electrical_type == self.data_electrical_type == "output":
            raise ValueError("two native output pins remain outside this review candidate")


def project_ethernet_management_same_net_evidence(
    source: EthernetManagementSameNetEvidence,
) -> CandidateEvidenceProjection:
    """Project the validated source pair into the existing report evidence."""
    return CandidateEvidenceProjection(
        rule_id=ETHERNET_MANAGEMENT_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "clock_pin": (source.clock_pin,),
            "clock_function": (source.clock_function,),
            "data_pin": (source.data_pin,),
            "data_function": (source.data_function,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class EthernetManagementSameNetCandidate(Candidate):
    """Candidate retaining the netlist that established its MDC/MDIO pair."""

    source_evidence: EthernetManagementSameNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: EthernetManagementSameNetEvidence,
        *,
        subject: str,
        message: str,
    ) -> EthernetManagementSameNetCandidate:
        projection = project_ethernet_management_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_ethernet_management_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Ethernet management candidate must match its typed source projection")
