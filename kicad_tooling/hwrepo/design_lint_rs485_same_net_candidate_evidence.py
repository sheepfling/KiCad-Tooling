"""Typed source records for RS-485 same-net review candidates."""

from __future__ import annotations

from dataclasses import dataclass

from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity, rs485_data_pin_role
from .rs485_line_functions import rs485_bus_line_role

RS485_AB_SAME_NET_RULE_ID: DesignLintRuleId = "bus.rs485_ab_same_net"
RS485_DATA_SAME_NET_RULE_ID: DesignLintRuleId = "bus.rs485_data_input_output_same_net"


def _current_reference(observed: NetlistContract, reference: str) -> str:
    matches = tuple(item for item in observed.components if item.casefold() == reference.casefold())
    if len(matches) != 1:
        raise ValueError("RS-485 same-net evidence requires one current component")
    current = matches[0]
    if not is_integrated_circuit_reference(current):
        raise ValueError("RS-485 same-net evidence requires an integrated circuit")
    if current.casefold() in {item.casefold() for item in observed.dnp_components}:
        raise ValueError("RS-485 same-net evidence requires a fitted component")
    return current


def _pin_inventory(observed: NetlistContract, reference: str) -> frozenset[str]:
    matches = tuple(
        numbers
        for component, numbers in observed.component_pin_numbers.items()
        if component.casefold() == reference.casefold()
    )
    if len(matches) != 1:
        raise ValueError("RS-485 same-net evidence requires one native pin inventory")
    return frozenset(number.casefold() for number in matches[0])


def _require_pin(
    observed: NetlistContract,
    reference: str,
    pin: str,
    function: str,
    role: str,
) -> None:
    pin_reference, separator, number = pin.rpartition(".")
    identified_role = (
        rs485_bus_line_role(function) if role in {"a", "b"} else rs485_data_pin_role(function)
    )
    functions = tuple(
        (current_pin, current_function)
        for current_pin, current_function in observed.pin_functions.items()
        if current_pin.casefold() == pin.casefold()
    )
    if (
        not separator
        or pin_reference.casefold() != reference.casefold()
        or number.casefold() not in _pin_inventory(observed, reference)
        or len(functions) != 1
        or functions[0] != (pin, function)
        or identified_role != role
    ):
        raise ValueError("RS-485 same-net pin must match its current native role and inventory")


def _require_unique_role(
    observed: NetlistContract,
    reference: str,
    role: str,
    expected_pin: str,
    expected_function: str,
) -> None:
    matches = tuple(
        (pin, function)
        for pin, function in observed.pin_functions.items()
        if pin.rpartition(".")[0].casefold() == reference.casefold()
        and (
            rs485_bus_line_role(function) == role
            if role in {"a", "b"}
            else rs485_data_pin_role(function) == role
        )
    )
    if matches != ((expected_pin, expected_function),):
        raise ValueError("RS-485 same-net evidence requires one current pin for each role")


def _require_explicit_identity(
    observed: NetlistContract, reference: str, identity_basis: str
) -> None:
    current = explicit_rs485_transceiver_identity(observed, reference)
    if current is None or current != identity_basis:
        raise ValueError("RS-485 identity evidence must match the current native component")


def _require_net(observed: NetlistContract, pin: str, net: str) -> None:
    if netlist_pin_net_index(observed).get(pin.casefold()) != frozenset((net,)):
        raise ValueError("RS-485 same-net assignment must match one current native net")


def _electrical_type(observed: NetlistContract, pin: str) -> str:
    return {
        current_pin.casefold(): value.strip().casefold()
        for current_pin, value in observed.pin_electrical_types.items()
    }.get(pin.casefold(), "unknown")


@dataclass(frozen=True, slots=True)
class Rs485AbSameNetFindingEvidence:
    """An exact fitted transceiver A/B pair and its shared native net."""

    observed: NetlistContract
    reference: str
    pin_a: str
    function_a: str
    pin_b: str
    function_b: str
    net: str
    identity_basis: str

    def __post_init__(self) -> None:
        if _current_reference(self.observed, self.reference) != self.reference:
            raise ValueError("RS-485 reference must preserve native spelling")
        _require_explicit_identity(self.observed, self.reference, self.identity_basis)
        _require_pin(self.observed, self.reference, self.pin_a, self.function_a, "a")
        _require_pin(self.observed, self.reference, self.pin_b, self.function_b, "b")
        _require_unique_role(self.observed, self.reference, "a", self.pin_a, self.function_a)
        _require_unique_role(self.observed, self.reference, "b", self.pin_b, self.function_b)
        _require_net(self.observed, self.pin_a, self.net)
        _require_net(self.observed, self.pin_b, self.net)
        if (
            _electrical_type(self.observed, self.pin_a)
            == _electrical_type(self.observed, self.pin_b)
            == "output"
        ):
            raise ValueError("Two native RS-485 output pins are excluded from this review")


@dataclass(frozen=True, slots=True)
class Rs485DataSameNetFindingEvidence:
    """An exact fitted transceiver D/DI and R/RO pair on one native net."""

    observed: NetlistContract
    reference: str
    driver_input_pin: str
    driver_input_function: str
    driver_input_electrical_type: str
    receiver_output_pin: str
    receiver_output_function: str
    receiver_output_electrical_type: str
    net: str
    identity_basis: str

    def __post_init__(self) -> None:
        if _current_reference(self.observed, self.reference) != self.reference:
            raise ValueError("RS-485 reference must preserve native spelling")
        _require_explicit_identity(self.observed, self.reference, self.identity_basis)
        _require_pin(
            self.observed,
            self.reference,
            self.driver_input_pin,
            self.driver_input_function,
            "tx",
        )
        _require_pin(
            self.observed,
            self.reference,
            self.receiver_output_pin,
            self.receiver_output_function,
            "rx",
        )
        _require_unique_role(
            self.observed,
            self.reference,
            "tx",
            self.driver_input_pin,
            self.driver_input_function,
        )
        _require_unique_role(
            self.observed,
            self.reference,
            "rx",
            self.receiver_output_pin,
            self.receiver_output_function,
        )
        _require_net(self.observed, self.driver_input_pin, self.net)
        _require_net(self.observed, self.receiver_output_pin, self.net)
        if (
            _electrical_type(self.observed, self.driver_input_pin)
            != self.driver_input_electrical_type
            or _electrical_type(self.observed, self.receiver_output_pin)
            != self.receiver_output_electrical_type
        ):
            raise ValueError("RS-485 electrical types must match current native pin evidence")
        if self.driver_input_electrical_type == self.receiver_output_electrical_type == "output":
            raise ValueError("Two native RS-485 output pins are excluded from this review")


def project_rs485_ab_same_net_evidence(
    source: Rs485AbSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the A/B source pair into the existing report fields."""
    return CandidateEvidenceProjection(
        rule_id=RS485_AB_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "A_pin": (source.pin_a,),
            "A_function": (source.function_a,),
            "B_pin": (source.pin_b,),
            "B_function": (source.function_b,),
            "net": (source.net,),
            "identity_basis": (source.identity_basis,),
        },
    )


def project_rs485_data_same_net_evidence(
    source: Rs485DataSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the D/DI and R/RO source pair into existing report fields."""
    return CandidateEvidenceProjection(
        rule_id=RS485_DATA_SAME_NET_RULE_ID,
        evidence={
            "component": (source.reference,),
            "driver_input_pin": (source.driver_input_pin,),
            "driver_input_function": (source.driver_input_function,),
            "driver_input_electrical_type": (source.driver_input_electrical_type,),
            "receiver_output_pin": (source.receiver_output_pin,),
            "receiver_output_function": (source.receiver_output_function,),
            "receiver_output_electrical_type": (source.receiver_output_electrical_type,),
            "net": (source.net,),
            "identity_basis": (source.identity_basis,),
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485AbSameNetCandidate(Candidate):
    """A/B review candidate retaining its exact typed netlist source."""

    source_evidence: Rs485AbSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485AbSameNetFindingEvidence,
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
            raise ValueError("RS-485 A/B candidate must match its typed source projection")


@dataclass(frozen=True, slots=True)
class Rs485DataSameNetCandidate(Candidate):
    """D/DI and R/RO review candidate retaining its exact typed netlist source."""

    source_evidence: Rs485DataSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485DataSameNetFindingEvidence,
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
            raise ValueError("RS-485 data candidate must match its typed source projection")
