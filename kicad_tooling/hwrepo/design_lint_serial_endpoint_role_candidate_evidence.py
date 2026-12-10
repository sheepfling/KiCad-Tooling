"""Typed source evidence for serial connector/controller role collisions."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Literal

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import connector_candidate_references
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .serial_participants import is_serial_ic_reference, serial_function_role_and_channel

SERIAL_ENDPOINT_ROLE_COLLISION_RULE_ID: DesignLintRuleId = "bus.serial_endpoint_role_collision"
SerialEndpointRole = Literal["tx", "rx"]


def serial_endpoint_role(value: str) -> SerialEndpointRole:
    """Return the one supported native serial endpoint role."""
    if value == "tx":
        return "tx"
    if value == "rx":
        return "rx"
    raise ValueError("Serial endpoint role must be TX or RX")


def _current_reference(observed: NetlistContract, reference: str) -> str:
    matches = tuple(key for key in observed.components if key.casefold() == reference.casefold())
    if len(matches) != 1 or matches[0] != reference:
        raise ValueError("Serial endpoint evidence requires one current component identity")
    if reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        raise ValueError("Serial endpoint evidence requires fitted components")
    return matches[0]


@dataclass(frozen=True, slots=True)
class SerialEndpointRoleCollisionFindingEvidence:
    """One connector/IC pair with exact native same-role pins on a direct net."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    connector: str
    controller: str
    role: SerialEndpointRole
    connector_pin: str
    controller_pin: str
    connector_function: str
    controller_function: str
    connector_pin_type: str
    controller_pin_type: str
    net: str

    def __post_init__(self) -> None:
        _current_reference(self.observed, self.connector)
        _current_reference(self.observed, self.controller)
        if self.connector.casefold() == self.controller.casefold():
            raise ValueError("Serial endpoint evidence requires distinct components")

        connector_scope = {
            reference.casefold() for reference in connector_candidate_references(self.observed)
        }
        connector_key = self.connector.casefold()
        controller_key = self.controller.casefold()
        if connector_key not in connector_scope and controller_key not in connector_scope:
            raise ValueError("Serial endpoint evidence requires current connector scope")
        if not (
            (connector_key in connector_scope and is_serial_ic_reference(self.controller))
            or (controller_key in connector_scope and is_serial_ic_reference(self.connector))
        ):
            raise ValueError("Serial endpoint evidence requires a connector/serial-IC pair")

        self._validate_endpoint(
            reference=self.connector,
            pin=self.connector_pin,
            function=self.connector_function,
            pin_type=self.connector_pin_type,
        )
        self._validate_endpoint(
            reference=self.controller,
            pin=self.controller_pin,
            function=self.controller_function,
            pin_type=self.controller_pin_type,
        )

        if self.connector_pin_type == self.controller_pin_type == "output":
            raise ValueError("Two native outputs are excluded from serial endpoint findings")
        self._validate_serial_pin_counts(connector_scope)
        self._validate_direct_net()

    def _validate_endpoint(
        self,
        *,
        reference: str,
        pin: str,
        function: str,
        pin_type: str,
    ) -> None:
        pin_reference, separator, number = pin.rpartition(".")
        if (
            not separator
            or not number
            or pin_reference.casefold() != reference.casefold()
            or pin_type != pin_type.strip().casefold()
            or not pin_type
        ):
            raise ValueError("Serial endpoint evidence requires normalized current pin records")

        current_functions = tuple(
            value
            for name, value in self.observed.pin_functions.items()
            if name.casefold() == pin.casefold()
        )
        identity = serial_function_role_and_channel(function)
        if current_functions != (function,) or identity is None or identity[0] != self.role:
            raise ValueError("Serial endpoint function must match its current native role")

        inventory = lookup_unique_casefold(self.observed.component_pin_numbers, reference)
        if inventory is None or not any(
            str(item).casefold() == number.casefold() for item in inventory
        ):
            raise ValueError("Serial endpoint pin must match one current native inventory")

        current_type = lookup_unique_casefold(self.observed.pin_electrical_types, pin)
        if current_type is None or current_type.strip().casefold() != pin_type:
            raise ValueError("Serial endpoint type must match its current native pin type")

        assignments = netlist_pin_net_index(self.observed).get(pin.casefold(), frozenset())
        if assignments != {self.net}:
            raise ValueError("Serial endpoint net must match its unique current assignment")

    def _validate_serial_pin_counts(self, connector_scope: AbstractSet[str]) -> None:
        counts = {self.connector.casefold(): 0, self.controller.casefold(): 0}
        components = {reference.casefold(): reference for reference in self.observed.components}
        dnp = {reference.casefold() for reference in self.observed.dnp_components}
        for pin, function in self.observed.pin_functions.items():
            reference, separator, number = pin.rpartition(".")
            key = reference.casefold()
            canonical = components.get(key)
            if (
                not separator
                or not number
                or canonical is None
                or key in dnp
                or (key not in connector_scope and not is_serial_ic_reference(canonical))
            ):
                continue
            inventory = lookup_unique_casefold(self.observed.component_pin_numbers, canonical)
            if inventory is None or not any(
                str(item).casefold() == number.casefold() for item in inventory
            ):
                continue
            if serial_function_role_and_channel(function) is not None and key in counts:
                counts[key] += 1
        if counts[self.connector.casefold()] != 2 or counts[self.controller.casefold()] != 2:
            raise ValueError(
                "Serial endpoint evidence requires two inventoried serial pins per peer"
            )

    def _validate_direct_net(self) -> None:
        assignments = netlist_pin_net_index(self.observed)
        connector_nets = assignments.get(self.connector_pin.casefold(), frozenset())
        controller_nets = assignments.get(self.controller_pin.casefold(), frozenset())
        if connector_nets != controller_nets or connector_nets != {self.net}:
            raise ValueError("Serial endpoint pins must share the exact current native net")

        pins = tuple(pins for name, pins in self.observed.nets.items() if name == self.net)
        selected = {self.connector_pin.casefold(), self.controller_pin.casefold()}
        if len(pins) != 1 or len(pins[0]) != 2 or {pin.casefold() for pin in pins[0]} != selected:
            raise ValueError("Serial endpoint net must contain exactly the two current pins")

        connector_scope = {
            reference.casefold() for reference in connector_candidate_references(self.observed)
        }
        endpoints = sorted(
            (
                (self.connector.casefold(), self.connector_pin.casefold()),
                (self.controller.casefold(), self.controller_pin.casefold()),
            )
        )
        left_key, _ = endpoints[0]
        expected_connector = left_key if left_key in connector_scope else endpoints[1][0]
        if self.connector.casefold() != expected_connector:
            raise ValueError("Serial endpoint evidence must preserve native endpoint ordering")


def project_serial_endpoint_role_collision_evidence(
    source: SerialEndpointRoleCollisionFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the native endpoint pair into the existing report fields."""
    role_label = source.role.upper()
    return CandidateEvidenceProjection(
        rule_id=SERIAL_ENDPOINT_ROLE_COLLISION_RULE_ID,
        evidence={
            "connector": (source.connector,),
            "controller": (source.controller,),
            "role": (role_label,),
            "pins": tuple(sorted((source.connector_pin, source.controller_pin), key=str.casefold)),
            "functions": tuple(
                sorted((source.connector_function, source.controller_function), key=str.casefold)
            ),
            "pin_types": tuple(sorted((source.connector_pin_type, source.controller_pin_type))),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class SerialEndpointRoleCollisionCandidate(Candidate):
    """Serial same-role candidate retaining its exact native source evidence."""

    source_evidence: SerialEndpointRoleCollisionFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SerialEndpointRoleCollisionFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> SerialEndpointRoleCollisionCandidate:
        projection = project_serial_endpoint_role_collision_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_serial_endpoint_role_collision_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Serial endpoint candidate must match its typed source projection")
