"""Source-bound candidate evidence for open-collector control pull-ups."""

from __future__ import annotations

from dataclasses import dataclass

from .control_input_inventory import control_input_family
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .digital_peer_voltage_analysis import (
    IC_REFERENCE,
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_types import VoltageNamedRail
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .resistor_paths import (
    VisibleResistorPath,
    positive_power_nets,
    visible_resistor_paths,
)

RULE_ID: DesignLintRuleId = "power.open_drain_control_input_pullup_voltage_review"
REVIEW_MESSAGE = (
    "A visible fitted resistor path pulls this open-collector control signal to a positive "
    "voltage-labeled rail that differs from at least one endpoint supply label. Review the "
    "output pin's absolute maximum, the receiver's VIH and absolute maximum, and power "
    "sequencing. Net labels do not establish actual voltage, device limits, or incompatibility; "
    "this prompt does not require level translation."
)
_OPEN_COLLECTOR_TYPES = frozenset({"open_collector"})


@dataclass(frozen=True, slots=True)
class OpenDrainControlVoltageCandidateSource:
    """Retain the exact netlist, resistor paths, endpoints, and voltage-label facts."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    signal_net: str
    output_pin: str
    input_pin: str
    pullup_paths: tuple[VisibleResistorPath, ...]
    pullup_rail: VoltageNamedRail
    output_supply: VoltageNamedRail
    input_supply: VoltageNamedRail

    def __post_init__(self) -> None:
        if self.netlist_sha256 is not None and (
            len(self.netlist_sha256) != 64
            or any(character not in "0123456789abcdef" for character in self.netlist_sha256)
        ):
            raise ValueError("Open-drain netlist identity must be a lowercase SHA-256")
        assignments = pin_assignment_index(self.observed)
        output_reference = _reference(self.output_pin)
        input_reference = _reference(self.input_pin)
        if output_reference.casefold() == input_reference.casefold():
            raise ValueError("Open-drain control endpoints must belong to distinct components")
        for pin in (self.output_pin, self.input_pin):
            if assignments.net_names_by_pin_key.get(pin.casefold()) != frozenset({self.signal_net}):
                raise ValueError("Open-drain endpoints must match the retained signal net")

        dnp = {reference.casefold() for reference in self.observed.dnp_components}
        if (
            output_reference.casefold() in dnp
            or input_reference.casefold() in dnp
            or not IC_REFERENCE.fullmatch(output_reference)
            or not IC_REFERENCE.fullmatch(input_reference)
            or output_reference.casefold() not in assignments.symbols_by_reference_key
            or input_reference.casefold() not in assignments.symbols_by_reference_key
        ):
            raise ValueError("Open-drain endpoints must be fitted ICs in the retained netlist")

        pin_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if pin_types.get(self.output_pin.casefold()) not in _OPEN_COLLECTOR_TYPES:
            raise ValueError("Open-drain output must retain its native open-collector pin type")
        if pin_types.get(self.input_pin.casefold()) != "input":
            raise ValueError("Open-drain control endpoint must retain its native input pin type")
        if control_input_family(_pin_function(self.observed, self.input_pin)) is None:
            raise ValueError("Open-drain receiver must retain a recognized control-input function")

        output_supply = unambiguous_voltage_named_supply(
            output_reference, self.observed, assignments
        )
        input_supply = unambiguous_voltage_named_supply(input_reference, self.observed, assignments)
        if output_supply != self.output_supply or input_supply != self.input_supply:
            raise ValueError("Open-drain endpoint rails must match the retained native netlist")

        targets = {
            net
            for net in positive_power_nets(self.observed)
            if nominal_voltage_from_net_name(net) is not None
        }
        paths = visible_resistor_paths(self.observed, targets).get(self.signal_net, ())
        rails = {path.rail_net for path in paths}
        if len(rails) != 1 or self.pullup_rail.net not in rails:
            raise ValueError("Open-drain pull-up must retain one unambiguous source rail")
        expected_paths = tuple(path for path in paths if path.rail_net == self.pullup_rail.net)
        if not self.pullup_paths or self.pullup_paths != expected_paths:
            raise ValueError("Open-drain resistor paths must match the retained native netlist")
        pullup_voltage = nominal_voltage_from_net_name(self.pullup_rail.net)
        if pullup_voltage is None or pullup_voltage != self.pullup_rail.voltage_v:
            raise ValueError("Open-drain pull-up label must retain its parsed nominal voltage")
        if (
            pullup_voltage == self.output_supply.voltage_v
            and pullup_voltage == self.input_supply.voltage_v
        ):
            raise ValueError("Open-drain candidates require a differing endpoint voltage label")


def project_open_drain_control_voltage_candidate(
    source: OpenDrainControlVoltageCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the established report fields from retained native evidence."""
    assignments = pin_assignment_index(source.observed)
    pullup_voltage = source.pullup_rail.voltage_v
    relations = tuple(
        relation
        for relation, supply in (
            ("pullup_higher_than_driver", source.output_supply),
            ("pullup_lower_than_driver", source.output_supply),
            ("pullup_higher_than_receiver", source.input_supply),
            ("pullup_lower_than_receiver", source.input_supply),
        )
        if (pullup_voltage > supply.voltage_v and "higher" in relation)
        or (pullup_voltage < supply.voltage_v and "lower" in relation)
    )
    evidence = {
        "signal_net": (source.signal_net,),
        "open_collector_output": (
            (
                f"{source.output_pin}: {_pin_function(source.observed, source.output_pin)} "
                f"({assignments.symbols_by_reference_key[_reference(source.output_pin).casefold()]})"
            ),
        ),
        "control_input": (
            (
                f"{source.input_pin}: {_pin_function(source.observed, source.input_pin)} "
                f"({assignments.symbols_by_reference_key[_reference(source.input_pin).casefold()]})"
            ),
        ),
        "pullup_paths": tuple(
            f"{'+'.join(path.references)} ({path.resistance_ohms:g} Ω): "
            f"{source.signal_net} ↔ {path.rail_net}"
            for path in source.pullup_paths
        ),
        "pullup_rail_label": (f"{source.pullup_rail.net}: {pullup_voltage} V",),
        "driver_supply_label": (f"{source.output_supply.net}: {source.output_supply.voltage_v} V",),
        "receiver_supply_label": (f"{source.input_supply.net}: {source.input_supply.voltage_v} V",),
        "pullup_label_relations": relations,
    }
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class OpenDrainControlVoltageCandidate(Candidate):
    """Finding whose report projection is checked against its retained source."""

    source_evidence: OpenDrainControlVoltageCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: OpenDrainControlVoltageCandidateSource,
    ) -> OpenDrainControlVoltageCandidate:
        projection = project_open_drain_control_voltage_candidate(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.output_pin} -> {source_evidence.input_pin} on "
                f"{source_evidence.signal_net}: open-collector pull-up voltage-domain review"
            ),
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_open_drain_control_voltage_candidate(self.source_evidence)
        expected_subject = (
            f"{self.source_evidence.output_pin} -> {self.source_evidence.input_pin} on "
            f"{self.source_evidence.signal_net}: open-collector pull-up voltage-domain review"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("Open-drain candidate must match its retained source")


def _reference(pin: str) -> str:
    reference, separator, _number = pin.rpartition(".")
    if not separator or not reference:
        raise ValueError("Open-drain pins must be qualified by a component reference")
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
