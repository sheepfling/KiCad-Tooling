"""Source-bound evidence for open-drain pull-up voltage review candidates."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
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
from .netlist_contract_models import NetlistContract
from .resistor_paths import VisibleResistorPath, positive_power_nets, visible_resistor_paths
from .return_nets import is_return_like_net_name

CONTROL_RULE_ID: DesignLintRuleId = "power.open_drain_control_input_pullup_voltage_review"
ALERT_RULE_ID: DesignLintRuleId = "power.open_drain_alert_input_pullup_voltage_review"

OpenDrainVoltageReviewKind = Literal["control", "alert"]

_OPEN_COLLECTOR_TYPES = frozenset({"open_collector"})
_ALERT_INPUT_FUNCTIONS = frozenset(
    {
        "alert",
        "alert#",
        "alert_n",
        "~{alert}",
        "smbalert",
        "smbalert#",
        "smbalert_n",
        "~{smbalert}",
        "int",
        "int#",
        "int_n",
        "~{int}",
        "irq",
        "irq#",
        "irq_n",
        "~{irq}",
        "drdy",
        "drdy_n",
        "~{drdy}",
    }
)


def is_open_drain_alert_input_function(function: str) -> bool:
    """Recognize only the exact alert and interrupt pin-function aliases."""
    return function.strip().casefold() in _ALERT_INPUT_FUNCTIONS


@dataclass(frozen=True, slots=True)
class OpenDrainVoltageObservation:
    """One observed open-collector link and its named pull-up and supply rails."""

    signal_net: str
    driver_pin: str
    receiver_pin: str
    driver_reference: str
    receiver_reference: str
    driver_function: str
    receiver_function: str
    driver_symbol: str
    receiver_symbol: str
    pullup_paths: tuple[VisibleResistorPath, ...]
    pullup_rail: str
    pullup_voltage_v: Decimal
    driver_supply: VoltageNamedRail | None
    receiver_supply: VoltageNamedRail | None
    relations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OpenDrainVoltageSourceEvidence:
    """A finding source bound to its exact current netlist and review kind."""

    observed: NetlistContract
    observation: OpenDrainVoltageObservation
    review_kind: OpenDrainVoltageReviewKind

    def __post_init__(self) -> None:
        self.validate_current_source()

    @property
    def rule_id(self) -> DesignLintRuleId:
        return CONTROL_RULE_ID if self.review_kind == "control" else ALERT_RULE_ID

    @property
    def input_evidence_key(self) -> Literal["control_input", "alert_input"]:
        return "control_input" if self.review_kind == "control" else "alert_input"

    @property
    def subject_suffix(self) -> str:
        if self.review_kind == "control":
            return "open-collector pull-up voltage-domain review"
        return "open-collector alert/interrupt pull-up voltage review"

    @property
    def signal_description(self) -> str:
        return "control" if self.review_kind == "control" else "alert/interrupt"

    @property
    def subject(self) -> str:
        self.validate_current_source()
        source = self.observation
        return (
            f"{source.driver_pin} -> {source.receiver_pin} on {source.signal_net}: "
            f"{self.subject_suffix}"
        )

    def validate_current_source(self) -> None:
        """Recheck endpoint roles, resistor paths, rail labels, and relations."""
        source = self.observation
        if self.review_kind not in ("control", "alert"):
            raise ValueError("open-drain voltage evidence requires a supported review kind")
        if not source.signal_net.strip() or is_return_like_net_name(source.signal_net):
            raise ValueError("open-drain voltage evidence requires an exact signal net")
        if nominal_voltage_from_net_name(source.signal_net) is not None:
            raise ValueError("open-drain voltage endpoints must share a signal net")

        assignments = pin_assignment_index(self.observed)
        dnp = {reference.casefold() for reference in self.observed.dnp_components}
        functions = casefolded_unique_index(self.observed.pin_functions)
        pin_types = {
            pin: value.strip().casefold()
            for pin, value in casefolded_unique_index(self.observed.pin_electrical_types).items()
        }
        endpoints = (
            (source.driver_pin, source.driver_reference, source.driver_function, "open_collector"),
            (source.receiver_pin, source.receiver_reference, source.receiver_function, "input"),
        )
        for pin, reference, function, expected_type in endpoints:
            pin_reference, separator, _number = pin.rpartition(".")
            reference_key = reference.casefold()
            canonical_reference = assignments.canonical_references_by_key.get(reference_key)
            if (
                not separator
                or pin_reference.casefold() != reference_key
                or canonical_reference is None
                or canonical_reference.casefold() != reference_key
                or not IC_REFERENCE.fullmatch(reference)
                or reference_key in dnp
                or reference_key not in assignments.symbols_by_reference_key
                or assignments.symbols_by_reference_key[reference_key]
                != (source.driver_symbol if pin == source.driver_pin else source.receiver_symbol)
                or pin_types.get(pin.casefold()) != expected_type
                or functions.get(pin.casefold()) != function
                or assignments.net_names_by_pin_key.get(pin.casefold())
                != frozenset((source.signal_net,))
            ):
                raise ValueError("open-drain voltage endpoint must match its current native pin")

        if source.driver_reference.casefold() == source.receiver_reference.casefold():
            raise ValueError("open-drain voltage endpoints must belong to distinct components")
        if self.review_kind == "control":
            if control_input_family(source.receiver_function) is None:
                raise ValueError("open-drain control review requires a recognized control input")
        elif not is_open_drain_alert_input_function(source.receiver_function):
            raise ValueError("open-drain alert review requires an exact supported input alias")

        if self.review_kind == "alert":
            device_pins = tuple(
                pin
                for pin in self.observed.nets.get(source.signal_net, ())
                if (reference := pin.rpartition(".")[0])
                and IC_REFERENCE.fullmatch(reference)
                and reference.casefold() not in dnp
                and assignments.net_names_by_pin_key.get(pin.casefold())
                == frozenset((source.signal_net,))
            )
            if {pin.casefold() for pin in device_pins} != {
                source.driver_pin.casefold(),
                source.receiver_pin.casefold(),
            }:
                raise ValueError("open-drain alert review requires exactly two fitted IC pins")

        target_nets = {
            net
            for net in positive_power_nets(self.observed)
            if nominal_voltage_from_net_name(net) is not None
        }
        paths_by_net = visible_resistor_paths(self.observed, target_nets)
        native_paths = next(
            (
                paths
                for net, paths in paths_by_net.items()
                if net.casefold() == source.signal_net.casefold()
            ),
            (),
        )
        if not native_paths or {path.rail_net for path in native_paths} != {source.pullup_rail}:
            raise ValueError("open-drain pull-up paths must resolve to one current positive rail")
        expected_paths = tuple(path for path in native_paths if path.rail_net == source.pullup_rail)
        if source.pullup_paths != expected_paths:
            raise ValueError("open-drain resistor-path evidence must match the current netlist")
        pullup_voltage = nominal_voltage_from_net_name(source.pullup_rail)
        if pullup_voltage is None or pullup_voltage != source.pullup_voltage_v:
            raise ValueError("open-drain pull-up voltage label must match its current rail name")

        driver_supply = unambiguous_voltage_named_supply(
            source.driver_reference, self.observed, assignments
        )
        receiver_supply = unambiguous_voltage_named_supply(
            source.receiver_reference, self.observed, assignments
        )
        if (
            driver_supply is None
            or receiver_supply is None
            or driver_supply != source.driver_supply
            or receiver_supply != source.receiver_supply
        ):
            raise ValueError("open-drain endpoint supplies must match current native evidence")
        expected_relations = tuple(
            relation
            for relation, supply in (
                ("pullup_higher_than_driver", driver_supply),
                ("pullup_lower_than_driver", driver_supply),
                ("pullup_higher_than_receiver", receiver_supply),
                ("pullup_lower_than_receiver", receiver_supply),
            )
            if (pullup_voltage > supply.voltage_v and "higher" in relation)
            or (pullup_voltage < supply.voltage_v and "lower" in relation)
        )
        if not expected_relations or source.relations != expected_relations:
            raise ValueError("open-drain voltage relations must match current named rail values")


def project_open_drain_voltage_evidence(
    source: OpenDrainVoltageSourceEvidence,
) -> CandidateEvidenceProjection:
    """Project the established report fields from current source-bound evidence."""
    source.validate_current_source()
    observation = source.observation
    assert observation.driver_supply is not None
    assert observation.receiver_supply is not None
    return CandidateEvidenceProjection(
        rule_id=source.rule_id,
        evidence={
            "signal_net": (observation.signal_net,),
            "open_collector_output": (
                (
                    f"{observation.driver_pin}: {observation.driver_function} "
                    f"({observation.driver_symbol})"
                ),
            ),
            source.input_evidence_key: (
                (
                    f"{observation.receiver_pin}: {observation.receiver_function} "
                    f"({observation.receiver_symbol})"
                ),
            ),
            "pullup_paths": tuple(
                f"{'+'.join(path.references)} ({path.resistance_ohms:g} Ω): "
                f"{observation.signal_net} ↔ {path.rail_net}"
                for path in observation.pullup_paths
            ),
            "pullup_rail_label": (f"{observation.pullup_rail}: {observation.pullup_voltage_v} V",),
            "driver_supply_label": (
                f"{observation.driver_supply.net}: {observation.driver_supply.voltage_v} V",
            ),
            "receiver_supply_label": (
                f"{observation.receiver_supply.net}: {observation.receiver_supply.voltage_v} V",
            ),
            "pullup_label_relations": observation.relations,
        },
    )


@dataclass(frozen=True, slots=True)
class OpenDrainVoltageCandidate(Candidate):
    """Candidate report whose fields remain bound to its typed native source."""

    source_evidence: OpenDrainVoltageSourceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: OpenDrainVoltageSourceEvidence,
    ) -> OpenDrainVoltageCandidate:
        projection = project_open_drain_voltage_evidence(source_evidence)
        message = (
            f"A visible fitted resistor path pulls this open-collector "
            f"{source_evidence.signal_description} signal to a positive voltage-labeled rail "
            "that differs from at least one endpoint supply label. Review the output pin's "
            "absolute maximum, the receiver's VIH and absolute maximum, and power sequencing. "
            "Net labels do not establish actual voltage, device limits, or incompatibility; this "
            "prompt does not require level translation."
        )
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_open_drain_voltage_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.evidence != projection.evidence
        ):
            raise ValueError("open-drain candidate fields must match their typed source projection")
