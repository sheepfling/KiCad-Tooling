"""Source-bound evidence projection for GPIO control-voltage review candidates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .digital_peer_voltage_analysis import (
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from .digital_peer_voltage_types import (
    DigitalPeerPinAssignmentIndex,
    DigitalPeerVoltageLintContext,
    VoltageNamedRail,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "power.gpio_to_control_input_voltage_review"
SupplyLabelRelation = Literal["output_higher", "output_lower"]
REVIEW_MESSAGE = (
    "A direct GPIO output is assigned to a named reset, enable, or boot control input, and the "
    "endpoint components have different explicit supply-label values. Review output-high range, "
    "receiver VIH and absolute-maximum limits, and power-off conditions. Rail names do not "
    "establish actual voltage, output range, input tolerance, or incompatibility; this prompt does "
    "not require level translation. A complete exact digital-peer voltage map is evaluated "
    "separately."
)


@dataclass(frozen=True, slots=True)
class GpioControlVoltageCandidateSource:
    """Retain the native observation, optional authored map, and selected rail facts."""

    observed: NetlistContract
    analysis: DigitalPeerVoltageAnalysis | None
    voltage_context: DigitalPeerVoltageLintContext | None
    netlist_sha256: Digest | None
    signal_net: str
    output_pin: str
    input_pin: str
    output_rail: VoltageNamedRail
    input_rail: VoltageNamedRail

    def __post_init__(self) -> None:
        if self.voltage_context is not None and self.voltage_context.analysis != self.analysis:
            raise ValueError("GPIO candidate analysis must match its retained voltage context")
        if self.netlist_sha256 is not None and (
            len(self.netlist_sha256) != 64
            or any(character not in "0123456789abcdef" for character in self.netlist_sha256)
        ):
            raise ValueError("GPIO control-voltage netlist identity must be a lowercase SHA-256")
        assignments = pin_assignment_index(self.observed)
        for pin in (self.output_pin, self.input_pin):
            if assignments.net_names_by_pin_key.get(pin.casefold()) != frozenset({self.signal_net}):
                raise ValueError(
                    "GPIO control-voltage endpoints must match the retained signal net"
                )
        output_reference = _reference(self.output_pin)
        input_reference = _reference(self.input_pin)
        if output_reference.casefold() == input_reference.casefold():
            raise ValueError("GPIO control-voltage endpoints must belong to distinct components")
        expected_output_rail = unambiguous_voltage_named_supply(
            output_reference, self.observed, assignments
        )
        expected_input_rail = unambiguous_voltage_named_supply(
            input_reference, self.observed, assignments
        )
        if expected_output_rail != self.output_rail or expected_input_rail != self.input_rail:
            raise ValueError("GPIO control-voltage rails must match the retained native netlist")
        if self.output_rail.voltage_v == self.input_rail.voltage_v:
            raise ValueError("GPIO control-voltage candidates require differing rail labels")

    @property
    def rail_relation(self) -> SupplyLabelRelation:
        """Return the relation already used by the review evidence."""
        return (
            "output_higher"
            if self.output_rail.voltage_v > self.input_rail.voltage_v
            else "output_lower"
        )


def project_gpio_control_voltage_candidate(
    source: GpioControlVoltageCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the established evidence fields from the retained native source."""
    assignments: DigitalPeerPinAssignmentIndex = pin_assignment_index(source.observed)
    output_function = _pin_function(source.observed, source.output_pin)
    input_function = _pin_function(source.observed, source.input_pin)
    output_reference = _reference(source.output_pin)
    input_reference = _reference(source.input_pin)
    evidence = {
        "signal_net": (source.signal_net,),
        "GPIO_output": (
            (
                f"{source.output_pin}: {output_function} "
                f"({assignments.symbols_by_reference_key[output_reference.casefold()]})"
            ),
        ),
        "control_input": (
            (
                f"{source.input_pin}: {input_function} "
                f"({assignments.symbols_by_reference_key[input_reference.casefold()]})"
            ),
        ),
        "output_supply_label": (f"{source.output_rail.net}: {source.output_rail.voltage_v} V",),
        "input_supply_label": (f"{source.input_rail.net}: {source.input_rail.voltage_v} V",),
        "supply_label_relation": (source.rail_relation,),
    }
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


def _reference(pin: str) -> str:
    reference, separator, _number = pin.rpartition(".")
    if not separator or not reference:
        raise ValueError("GPIO control-voltage pins must be qualified by a component reference")
    return reference


def _pin_function(observed: NetlistContract, pin: str) -> str:
    return next(
        (
            function
            for key, function in observed.pin_functions.items()
            if key.casefold() == pin.casefold()
        ),
        "",
    )


@dataclass(frozen=True, slots=True)
class GpioControlVoltageCandidate(Candidate):
    """Finding whose report fields are checked against its retained source."""

    source_evidence: GpioControlVoltageCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: GpioControlVoltageCandidateSource,
    ) -> GpioControlVoltageCandidate:
        projection = project_gpio_control_voltage_candidate(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.output_pin} -> {source_evidence.input_pin}: "
                "GPIO-to-control voltage-domain review"
            ),
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_gpio_control_voltage_candidate(self.source_evidence)
        expected_subject = (
            f"{self.source_evidence.output_pin} -> {self.source_evidence.input_pin}: "
            "GPIO-to-control voltage-domain review"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("GPIO control-voltage candidate must match its retained source")
