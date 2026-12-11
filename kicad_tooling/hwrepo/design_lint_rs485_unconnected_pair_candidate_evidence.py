"""Source-bound candidate evidence for open RS-485 endpoint pairs."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity, rs485_data_pin_role
from .rs485_line_functions import rs485_bus_line_role

RS485_DATA_OPEN_PIN_RULE_ID: DesignLintRuleId = "bus.rs485_unconnected_data_pin"
RS485_LINE_OPEN_PIN_RULE_ID: DesignLintRuleId = "bus.rs485_unconnected_line_pin"

Rs485OpenPairKind = Literal["data", "line"]
Rs485OpenPairRole = Literal["driver-input", "receiver-output", "a", "b"]
Rs485DataEndpointRole = Literal["driver-input", "receiver-output"]
Rs485LineEndpointRole = Literal["a", "b"]


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedPairFindingEvidence:
    """An open RS-485 pin and its assigned pair member bound to one netlist."""

    observed: NetlistContract
    pair_kind: Rs485OpenPairKind
    reference: str
    open_pin: str
    open_function: str
    open_role: Rs485OpenPairRole
    paired_pin: str
    paired_function: str
    paired_role: Rs485DataEndpointRole | None
    paired_net: str
    identity_basis: str
    component_pin_inventory: tuple[str, ...]
    _source_netlist_json: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_source_netlist_json", self.observed.model_dump_json())
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Recheck fitted identity, complete roles, inventory, and exact assignments."""
        if self.observed.model_dump_json() != self._source_netlist_json:
            raise ValueError("RS-485 unconnected-pair evidence is stale against its source netlist")

        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.reference.casefold()
        )
        if references != (self.reference,) or not is_integrated_circuit_reference(self.reference):
            raise ValueError("RS-485 open-pair evidence requires one current IC reference")
        if self.reference.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("RS-485 open-pair evidence requires a fitted component")

        identity = explicit_rs485_transceiver_identity(self.observed, self.reference)
        if identity is None or identity != self.identity_basis:
            raise ValueError("RS-485 open-pair identity must match current native evidence")

        inventory = lookup_unique_casefold(self.observed.component_pin_numbers, self.reference)
        if inventory is None or not inventory:
            raise ValueError("RS-485 open-pair evidence requires a complete pin inventory")
        inventory_numbers = tuple(number.casefold() for number in inventory)
        if len(set(inventory_numbers)) != len(inventory_numbers):
            raise ValueError("RS-485 open-pair pin inventory must have unique numbers")
        if self.component_pin_inventory != tuple(sorted(inventory_numbers)):
            raise ValueError("RS-485 open-pair inventory must match the current native source")

        current_functions: list[tuple[str, str, str]] = []
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            if separator and reference.casefold() == self.reference.casefold():
                current_functions.append((pin, number, function))
        function_numbers = tuple(number.casefold() for _, number, _ in current_functions)
        if len(set(function_numbers)) != len(function_numbers) or set(function_numbers) != set(
            inventory_numbers
        ):
            raise ValueError("RS-485 open-pair functions must match the complete native inventory")

        if self.pair_kind == "data":
            self._validate_data_roles(current_functions)
        else:
            self._validate_line_roles(current_functions)

        assignments = netlist_pin_net_index(self.observed)
        open_nets = assignments.get(self.open_pin.casefold(), frozenset())
        paired_nets = assignments.get(self.paired_pin.casefold(), frozenset())
        if open_nets:
            raise ValueError("RS-485 open pin must remain unassigned in the source netlist")
        if paired_nets != {self.paired_net}:
            raise ValueError("RS-485 paired pin must retain its one exact source net")

    def _validate_data_roles(self, current_functions: Iterable[tuple[str, str, str]]) -> None:
        roles: dict[str, list[tuple[str, str]]] = {"tx": [], "rx": []}
        for pin, _number, function in current_functions:
            role = rs485_data_pin_role(function)
            if role is not None:
                roles[role].append((pin, function))
        if len(roles["tx"]) != 1 or len(roles["rx"]) != 1:
            raise ValueError("RS-485 data evidence requires one current D/R pair")

        if self.open_role == "driver-input":
            open_member, paired_member = roles["tx"][0], roles["rx"][0]
            expected_paired_role: Rs485DataEndpointRole = "receiver-output"
        elif self.open_role == "receiver-output":
            open_member, paired_member = roles["rx"][0], roles["tx"][0]
            expected_paired_role = "driver-input"
        else:
            raise ValueError("RS-485 data evidence requires a D/R endpoint role")
        if self.paired_role != expected_paired_role:
            raise ValueError("RS-485 data paired role must match the current D/R pair")
        if open_member != (self.open_pin, self.open_function):
            raise ValueError("RS-485 open data pin must match its current native role")
        if paired_member != (self.paired_pin, self.paired_function):
            raise ValueError("RS-485 paired data pin must match its current native role")

    def _validate_line_roles(self, current_functions: Iterable[tuple[str, str, str]]) -> None:
        if self.paired_role is not None or self.open_role not in {"a", "b"}:
            raise ValueError("RS-485 line evidence requires one A/B endpoint role")
        roles: dict[str, list[tuple[str, str]]] = {"a": [], "b": []}
        for pin, _number, function in current_functions:
            role = rs485_bus_line_role(function)
            if role is not None:
                roles[role].append((pin, function))
        if len(roles["a"]) != 1 or len(roles["b"]) != 1:
            raise ValueError("RS-485 line evidence requires one current A/B pair")
        paired_role = "b" if self.open_role == "a" else "a"
        if roles[self.open_role][0] != (self.open_pin, self.open_function):
            raise ValueError("RS-485 open line pin must match its current native role")
        if roles[paired_role][0] != (self.paired_pin, self.paired_function):
            raise ValueError("RS-485 paired line pin must match its current native role")


def project_rs485_unconnected_pair_evidence(
    source: Rs485UnconnectedPairFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project each pair kind into its unchanged rule-specific report fields."""
    source.validate_current_source()
    if source.pair_kind == "data":
        if source.paired_role is None:
            raise ValueError("RS-485 data evidence requires the paired endpoint role")
        evidence = {
            source.open_pin: (),
            "function": (source.open_function,),
            "rs485_data_role": (source.open_role,),
            "paired_pin": (source.paired_pin,),
            "paired_function": (source.paired_function,),
            "paired_role": (source.paired_role,),
            "paired_net": (source.paired_net,),
            "identity_basis": (source.identity_basis,),
        }
        return CandidateEvidenceProjection(rule_id=RS485_DATA_OPEN_PIN_RULE_ID, evidence=evidence)

    evidence = {
        "component": (source.reference,),
        "open_pin": (source.open_pin,),
        "open_function": (source.open_function,),
        "open_role": (source.open_role,),
        "paired_pin": (source.paired_pin,),
        "paired_function": (source.paired_function,),
        "paired_net": (source.paired_net,),
        "identity_basis": (source.identity_basis,),
        "component_pin_inventory": source.component_pin_inventory,
    }
    return CandidateEvidenceProjection(rule_id=RS485_LINE_OPEN_PIN_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedPairCandidate(Candidate):
    """RS-485 open-pair candidate retaining its exact source evidence."""

    source_evidence: Rs485UnconnectedPairFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485UnconnectedPairFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> Rs485UnconnectedPairCandidate:
        projection = project_rs485_unconnected_pair_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_unconnected_pair_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("RS-485 open-pair fields must match their source projection")
