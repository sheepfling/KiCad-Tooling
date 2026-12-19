"""Source-bound evidence for GPIO-to-control-input voltage reviews."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .control_input_inventory import control_input_family
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .digital_peer_voltage_analysis import (
    IC_REFERENCE,
    fully_mapped_endpoint_pair,
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from .digital_peer_voltage_types import VoltageNamedRail
from .netlist_contract_models import NetlistContract
from .return_nets import is_return_like_net_name

_RULE_ID: DesignLintRuleId = "power.gpio_to_control_input_voltage_review"
_GPIO_OUTPUT_FUNCTION = re.compile(r"^(?:(?:GPIO|IO)\d*|P[A-Z]\d+)$", re.IGNORECASE)
_RAIL_RELATIONS = ("output_higher", "output_lower")


def is_gpio_output_function(function: str) -> bool:
    """Recognize the bounded native GPIO and port-pin function forms."""
    return _GPIO_OUTPUT_FUNCTION.fullmatch(function.strip()) is not None


@dataclass(frozen=True, slots=True)
class GpioControlInputVoltageEvidence:
    """One direct GPIO/control link bound to its native pins and named rails."""

    observed: NetlistContract
    analysis: DigitalPeerVoltageAnalysis | None
    signal_net: str
    output_pin: str
    input_pin: str
    output_function: str
    input_function: str
    output_rail: VoltageNamedRail
    input_rail: VoltageNamedRail
    rail_relation: Literal["output_higher", "output_lower"]

    def __post_init__(self) -> None:
        self.validate_current_source()

    @property
    def subject(self) -> str:
        self.validate_current_source()
        return f"{self.output_pin} -> {self.input_pin}: GPIO-to-control voltage-domain review"

    def validate_current_source(self) -> None:
        """Recheck endpoint roles, assignments, supply clues, and map precedence."""
        if not self.signal_net.strip() or not self.output_pin.strip() or not self.input_pin.strip():
            raise ValueError("GPIO control-voltage evidence requires exact pin and net identities")

        assignments = pin_assignment_index(self.observed)
        dnp = {reference.casefold() for reference in self.observed.dnp_components}
        functions = casefolded_unique_index(self.observed.pin_functions)
        electrical_types = {
            pin: value.strip().casefold()
            for pin, value in casefolded_unique_index(self.observed.pin_electrical_types).items()
        }

        endpoints = (
            (self.output_pin, self.output_function, "output"),
            (self.input_pin, self.input_function, "input"),
        )
        references: list[str] = []
        for pin, expected_function, expected_type in endpoints:
            reference, separator, _number = pin.rpartition(".")
            reference_key = reference.casefold()
            canonical_reference = assignments.canonical_references_by_key.get(reference_key)
            if (
                not separator
                or canonical_reference is None
                or not IC_REFERENCE.fullmatch(canonical_reference)
                or reference_key in dnp
                or reference_key not in assignments.symbols_by_reference_key
                or electrical_types.get(pin.casefold()) != expected_type
                or functions.get(pin.casefold()) != expected_function
                or assignments.net_names_by_pin_key.get(pin.casefold())
                != frozenset((self.signal_net,))
            ):
                raise ValueError("GPIO control-voltage endpoint must match its current native pin")
            references.append(canonical_reference)

        if references[0].casefold() == references[1].casefold():
            raise ValueError("GPIO control-voltage endpoints must belong to distinct components")
        if not is_gpio_output_function(self.output_function):
            raise ValueError("GPIO control-voltage source must retain a recognized GPIO function")
        if control_input_family(self.input_function) is None:
            raise ValueError("GPIO control-voltage receiver must retain a recognized control role")
        if (
            is_return_like_net_name(self.signal_net)
            or nominal_voltage_from_net_name(self.signal_net) is not None
        ):
            raise ValueError("GPIO control-voltage endpoints must share a signal net")

        output_rail = unambiguous_voltage_named_supply(references[0], self.observed, assignments)
        input_rail = unambiguous_voltage_named_supply(references[1], self.observed, assignments)
        if output_rail is None or input_rail is None:
            raise ValueError("GPIO control-voltage evidence requires unambiguous named supplies")
        if output_rail != self.output_rail or input_rail != self.input_rail:
            raise ValueError(
                "GPIO control-voltage rail evidence must match current native supplies"
            )
        if output_rail.voltage_v == input_rail.voltage_v:
            raise ValueError("GPIO control-voltage evidence requires different rail-label values")

        expected_relation: Literal["output_higher", "output_lower"] = (
            "output_higher" if output_rail.voltage_v > input_rail.voltage_v else "output_lower"
        )
        if self.rail_relation != expected_relation or self.rail_relation not in _RAIL_RELATIONS:
            raise ValueError("GPIO control-voltage relation must match the named rail values")

        if fully_mapped_endpoint_pair(
            output_reference=references[0],
            output_pin=self.output_pin,
            input_reference=references[1],
            input_pin=self.input_pin,
            net=self.signal_net,
            analysis=self.analysis,
            observed=self.observed,
            assignments=assignments,
        ):
            raise ValueError("A complete exact digital-peer voltage map supersedes this finding")


def project_gpio_control_input_voltage_evidence(
    source: GpioControlInputVoltageEvidence,
) -> CandidateEvidenceProjection:
    """Project the existing GPIO voltage finding fields from current evidence."""
    source.validate_current_source()
    assignments = pin_assignment_index(source.observed)
    output_reference = source.output_pin.rsplit(".", 1)[0]
    input_reference = source.input_pin.rsplit(".", 1)[0]
    output_symbol = assignments.symbols_by_reference_key[output_reference.casefold()]
    input_symbol = assignments.symbols_by_reference_key[input_reference.casefold()]
    return CandidateEvidenceProjection(
        rule_id=_RULE_ID,
        evidence={
            "signal_net": (source.signal_net,),
            "GPIO_output": (f"{source.output_pin}: {source.output_function} ({output_symbol})",),
            "control_input": (f"{source.input_pin}: {source.input_function} ({input_symbol})",),
            "output_supply_label": (f"{source.output_rail.net}: {source.output_rail.voltage_v} V",),
            "input_supply_label": (f"{source.input_rail.net}: {source.input_rail.voltage_v} V",),
            "supply_label_relation": (source.rail_relation,),
        },
    )


@dataclass(frozen=True, slots=True)
class GpioControlInputVoltageCandidate(Candidate):
    """Candidate whose report fields remain bound to its typed source evidence."""

    source_evidence: GpioControlInputVoltageEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: GpioControlInputVoltageEvidence,
        *,
        message: str,
    ) -> GpioControlInputVoltageCandidate:
        projection = project_gpio_control_input_voltage_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_gpio_control_input_voltage_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.evidence != projection.evidence
        ):
            raise ValueError("GPIO control-voltage fields must match their typed source projection")
