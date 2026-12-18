"""Cross-check authored electrical analysis requirements for contradictions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
    ComponentVoltageRatingAnalysis,
)
from .connector_contact_rating_models import ConnectorContactRatingAnalysis
from .control_input_models import ControlInputsAnalysis
from .electrical_combined_pin_closure import validate_combined_pin_closure
from .electrical_power_assignment_inventory import (
    ExactPinNetAssignment,
    power_connectivity_endpoint_assignments,
    with_endpoint_assignments,
)
from .fuse_selectivity_assignments import upstream_fuse_assignments
from .grounding_models import GroundingAnalysis
from .i2c_pullup_models import I2cPullupAnalysis
from .mosfet_stress_models import MosfetStressAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis, PinRelationshipRule
from .pin_relationship_closure import validate_pin_relationship_closure
from .power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
)


@dataclass(frozen=True, slots=True)
class AuthoredPinNetAssignment:
    """One authored pin/net relationship with its requirement provenance."""

    pin: str
    net: str
    source: str


def validate_grounding_pin_relationship_consistency(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    pin_connectivity: (PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None),
) -> None:
    """Reject grounding and pin rules that cannot both hold on one netlist."""
    if not isinstance(grounding, GroundingAnalysis) or not isinstance(
        pin_connectivity, PinConnectivityAnalysis
    ):
        return

    _validate_rules_against_exact_nets(
        pin_connectivity,
        _grounding_net_assignments(grounding),
        "Grounding and pin-connectivity requirements",
        grounding=True,
    )


def validate_grounding_power_consistency(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> None:
    """Reject exact grounding and power maps that assign one pin to different nets."""
    if not isinstance(grounding, GroundingAnalysis) or not isinstance(
        power, PowerConnectivityAnalysis
    ):
        return

    grounding_nets = _grounding_net_assignments(grounding)
    mandatory_nets, optional_groups = power_connectivity_endpoint_assignments(power)
    for pin_key, power_assignment in mandatory_nets.items():
        grounding_assignment = grounding_nets.get(pin_key)
        if grounding_assignment is not None and grounding_assignment.net != power_assignment.net:
            _raise_grounding_power_conflict(
                power_assignment.pin, grounding_assignment.net, power_assignment.net
            )

    for optional_assignment in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in optional_assignment.group.endpoints:
            conflicts = _endpoint_grounding_conflicts(
                grounding_nets, endpoint, optional_assignment.net
            )
            if not conflicts:
                break
            blocked_alternatives.append(f"{endpoint.id!r}: {', '.join(conflicts)}")
        else:
            raise ValueError(
                "Grounding and power-connectivity requirements conflict for source group "
                f"{optional_assignment.group.id!r}: every alternative endpoint conflicts; "
                f"{'; '.join(blocked_alternatives)}."
            )


def validate_exact_assignment_consistency(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    voltage_ratings: (
        ComponentVoltageRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ),
    power_ratings: (ComponentPowerRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None),
    connector_contact_ratings: (
        ConnectorContactRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ),
    mosfet_stress: MosfetStressAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    i2c_pullups: I2cPullupAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    control_inputs: ControlInputsAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    additional_assignments: tuple[AuthoredPinNetAssignment, ...] = (),
    pin_connectivity: PinConnectivityAnalysis
    | AnalysisNotApplicable
    | AnalysisPending
    | None = None,
) -> None:
    """Reject exact pin/net and relationship requirements that contradict one another."""
    assignment_rows = list(additional_assignments)
    for label, analysis in (
        ("component voltage rating", voltage_ratings),
        ("component power rating", power_ratings),
    ):
        if not isinstance(analysis, (ComponentVoltageRatingAnalysis, ComponentPowerRatingAnalysis)):
            continue
        for requirement in analysis.requirements:
            for pin, net in zip(requirement.pins, requirement.nets, strict=True):
                assignment_rows.append(
                    AuthoredPinNetAssignment(
                        pin=pin,
                        net=net,
                        source=f"{label} {requirement.id!r}",
                    )
                )
            if isinstance(requirement, ComponentPowerRatingRequirement):
                assignment_rows.extend(
                    AuthoredPinNetAssignment(
                        pin=pin, net=net, source=f"upstream fuse selectivity {requirement.id!r}"
                    )
                    for pin, net in upstream_fuse_assignments(requirement)
                )

    if isinstance(connector_contact_ratings, ConnectorContactRatingAnalysis):
        for requirement in connector_contact_ratings.requirements:
            for contact in requirement.contacts:
                pin = f"{requirement.reference}.{contact.pin_number}"
                assignment_rows.append(
                    AuthoredPinNetAssignment(
                        pin=pin,
                        net=contact.expected_net,
                        source=f"connector contact rating {requirement.id!r}/{contact.id!r}",
                    )
                )
                if contact.voltage_limit is not None:
                    limit = contact.voltage_limit
                    assignment_rows.append(
                        AuthoredPinNetAssignment(
                            pin=f"{requirement.reference}.{limit.reference_pin_number}",
                            net=limit.expected_reference_net,
                            source=f"connector voltage reference {requirement.id!r}/{contact.id!r}",
                        )
                    )

    if isinstance(mosfet_stress, MosfetStressAnalysis):
        for requirement in mosfet_stress.requirements:
            for role, pin, net in (
                ("drain", requirement.drain_pin, requirement.drain_net),
                ("gate", requirement.gate_pin, requirement.gate_net),
                ("source", requirement.source_pin, requirement.source_net),
            ):
                assignment_rows.append(
                    AuthoredPinNetAssignment(
                        pin=pin,
                        net=net,
                        source=f"MOSFET stress {role} map {requirement.id!r}",
                    )
                )

    if isinstance(i2c_pullups, I2cPullupAnalysis):
        for array in i2c_pullups.arrays:
            for channel in array.channels:
                for role, pin, net in (
                    ("signal", channel.signal_pin, channel.signal_net),
                    ("rail", channel.rail_pin, channel.rail_net),
                ):
                    assignment_rows.append(
                        AuthoredPinNetAssignment(
                            pin=pin,
                            net=net,
                            source=(
                                f"I2C pull-up array {array.reference!r} channel "
                                f"{channel.id!r} {role} map"
                            ),
                        )
                    )

    if isinstance(control_inputs, ControlInputsAnalysis):
        for signal in control_inputs.signals:
            for endpoint in signal.endpoints:
                assignment_rows.append(
                    AuthoredPinNetAssignment(
                        pin=endpoint.pin,
                        net=signal.signal_net,
                        source=(f"control signal {signal.id!r} {endpoint.role} endpoint map"),
                    )
                )
            if signal.bias.mode == "local":
                for array in signal.bias.arrays:
                    for channel in array.channels:
                        for role, pin, net in (
                            ("signal", channel.signal_pin, signal.signal_net),
                            ("bias", channel.bias_pin, channel.bias_net),
                        ):
                            assignment_rows.append(
                                AuthoredPinNetAssignment(
                                    pin=pin,
                                    net=net,
                                    source=(
                                        f"control bias array {array.reference!r} channel "
                                        f"{channel.id!r} {role} pin map"
                                    ),
                                )
                            )

    assignments = _unique_authored_assignments(tuple(assignment_rows))
    if not assignments:
        _validate_combined_relationships(
            pin_connectivity,
            assignments,
            grounding,
            power if isinstance(power, PowerConnectivityAnalysis) else None,
        )
        return

    if isinstance(pin_connectivity, PinConnectivityAnalysis):
        exact_nets = MappingProxyType(
            {
                pin: ExactPinNetAssignment(pin=assignment.pin, net=assignment.net)
                for pin, assignment in assignments.items()
            }
        )
        _validate_rules_against_exact_nets(
            pin_connectivity, exact_nets, "Exact pin/net and pin-connectivity requirements"
        )

    if isinstance(grounding, GroundingAnalysis):
        ground_nets = _grounding_net_assignments(grounding)
        for pin_key, rating_assignment in assignments.items():
            ground_assignment = ground_nets.get(pin_key)
            if ground_assignment is not None and ground_assignment.net != rating_assignment.net:
                raise ValueError(
                    "Exact pin/net and grounding requirements conflict for pin "
                    f"{rating_assignment.pin!r}: {rating_assignment.source} assigns "
                    f"{rating_assignment.net!r}, while grounding assigns "
                    f"{ground_assignment.net!r}."
                )

    if not isinstance(power, PowerConnectivityAnalysis):
        _validate_combined_relationships(pin_connectivity, assignments, grounding, None)
        return

    mandatory_nets, optional_groups = power_connectivity_endpoint_assignments(power)
    for pin_key, power_assignment in mandatory_nets.items():
        rating_assignment = assignments.get(pin_key)
        if rating_assignment is not None and rating_assignment.net != power_assignment.net:
            raise ValueError(
                "Exact pin/net and power-connectivity requirements conflict for pin "
                f"{power_assignment.pin!r}: {rating_assignment.source} assigns "
                f"{rating_assignment.net!r}, while the power map assigns "
                f"{power_assignment.net!r}."
            )

    for optional_assignment in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in optional_assignment.group.endpoints:
            conflicts = [
                f"{pin} is assigned to {rating_assignment.net!r} but mapped to "
                f"{optional_assignment.net!r}"
                for pin in endpoint.pins
                if (rating_assignment := assignments.get(pin.casefold())) is not None
                and rating_assignment.net != optional_assignment.net
            ]
            if not conflicts:
                break
            blocked_alternatives.append(f"{endpoint.id!r}: {', '.join(conflicts)}")
        else:
            raise ValueError(
                "Exact pin/net and power-connectivity requirements conflict for source "
                f"group {optional_assignment.group.id!r}: every alternative endpoint conflicts; "
                f"{'; '.join(blocked_alternatives)}."
            )
    _validate_combined_relationships(pin_connectivity, assignments, grounding, power)


def _validate_combined_relationships(
    relationships: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    assignments: Mapping[str, AuthoredPinNetAssignment],
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    power: PowerConnectivityAnalysis | None,
) -> None:
    if not isinstance(relationships, PinConnectivityAnalysis):
        if power is None:
            return
        relationships = None
    sources = [{pin: assignment.net for pin, assignment in assignments.items()}]
    if isinstance(grounding, GroundingAnalysis):
        sources.append(
            {
                pin: assignment.net
                for pin, assignment in _grounding_net_assignments(grounding).items()
            }
        )
    optional = ()
    if power is not None:
        mandatory, optional = power_connectivity_endpoint_assignments(power)
        sources.append({pin: assignment.net for pin, assignment in mandatory.items()})
    try:
        validate_combined_pin_closure(relationships, tuple(sources), optional)
    except ValueError as exc:
        raise ValueError(
            f"Combined exact pin/net and pin-connectivity requirements conflict: {exc}"
        ) from exc


def _unique_authored_assignments(
    rows: tuple[AuthoredPinNetAssignment, ...],
) -> Mapping[str, AuthoredPinNetAssignment]:
    """Build an immutable pin index and reject conflicting exact assignments."""
    assignments: dict[str, AuthoredPinNetAssignment] = {}
    for current in rows:
        pin_key = current.pin.casefold()
        previous = assignments.get(pin_key)
        if previous is not None and previous.net != current.net:
            raise ValueError(
                "Exact pin/net requirements conflict for pin "
                f"{current.pin!r}: {previous.source} assigns {previous.net!r}, while "
                f"{current.source} assigns {current.net!r}."
            )
        assignments[pin_key] = current
    return MappingProxyType(assignments)


def validate_power_pin_relationship_consistency(
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> None:
    """Reject pin rules that contradict mandatory authored power endpoints."""
    if not isinstance(power, PowerConnectivityAnalysis) or not isinstance(
        pin_connectivity, PinConnectivityAnalysis
    ):
        return

    mandatory_nets, optional_groups = power_connectivity_endpoint_assignments(power)

    label = "Power-connectivity and pin-connectivity requirements"
    _validate_rules_against_exact_nets(pin_connectivity, mandatory_nets, label)
    for optional_assignment in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in optional_assignment.group.endpoints:
            assignments = with_endpoint_assignments(
                mandatory_nets, endpoint, optional_assignment.net
            )
            conflict = _first_rule_conflict(
                pin_connectivity.rules,
                assignments,
            )
            if conflict is None:
                try:
                    validate_pin_relationship_closure(
                        pin_connectivity.rules,
                        {pin: assignment.net for pin, assignment in assignments.items()},
                    )
                except ValueError as exc:
                    blocked_alternatives.append(
                        f"{endpoint.id!r} conflicts through common-net relationships: {exc}"
                    )
                    continue
                break
            rule, reason = conflict
            blocked_alternatives.append(
                f"{endpoint.id!r} conflicts with pin rule {rule.id!r}: {reason}"
            )
        else:
            details = "; ".join(blocked_alternatives)
            raise ValueError(
                f"{label} conflict for source group {optional_assignment.group.id!r}: "
                "every alternative endpoint "
                f"conflicts; {details}."
            )


def _grounding_net_assignments(
    grounding: GroundingAnalysis,
) -> Mapping[str, ExactPinNetAssignment]:
    return MappingProxyType(
        {
            pin.casefold(): ExactPinNetAssignment(pin=pin, net=domain.net)
            for domain in grounding.domains
            for pin in domain.pins
        }
    )


def _endpoint_grounding_conflicts(
    grounding_nets: Mapping[str, ExactPinNetAssignment],
    endpoint: PowerPinEndpointRequirement,
    power_net: str,
) -> list[str]:
    return [
        f"{pin} is grounded on {ground_net!r} but mapped to {power_net!r}"
        for pin in endpoint.pins
        if (assignment := grounding_nets.get(pin.casefold())) is not None
        and (ground_net := assignment.net) != power_net
    ]


def _raise_grounding_power_conflict(pin: str, grounding_net: str, power_net: str) -> None:
    raise ValueError(
        "Grounding and power-connectivity requirements conflict for pin "
        f"{pin!r}: grounding assigns {grounding_net!r}, while the power map assigns "
        f"{power_net!r}."
    )


def _validate_rules_against_exact_nets(
    pin_connectivity: PinConnectivityAnalysis,
    assignments: Mapping[str, ExactPinNetAssignment],
    label: str,
    *,
    grounding: bool = False,
) -> None:
    conflict = _first_rule_conflict(pin_connectivity.rules, assignments, grounding=grounding)
    if conflict is not None:
        rule, reason = conflict
        _raise_conflict(rule, label, reason)
    try:
        validate_pin_relationship_closure(
            pin_connectivity.rules, {pin: assignment.net for pin, assignment in assignments.items()}
        )
    except ValueError as exc:
        raise ValueError(f"{label} conflict through common-net relationships: {exc}") from exc


def _first_rule_conflict(
    rules: tuple[PinRelationshipRule, ...],
    assignments: Mapping[str, ExactPinNetAssignment],
    *,
    grounding: bool = False,
) -> tuple[PinRelationshipRule, str] | None:
    for rule in rules:
        reason = _rule_conflict(rule, assignments, grounding=grounding)
        if reason is not None:
            return rule, reason
    return None


def _rule_conflict(
    rule: PinRelationshipRule,
    assignments: Mapping[str, ExactPinNetAssignment],
    *,
    grounding: bool = False,
) -> str | None:
    assigned = {
        pin.casefold(): assignments[pin.casefold()]
        for pin in rule.pins
        if pin.casefold() in assignments
    }
    if rule.topology == "unconnected" and assigned:
        pins = ", ".join(sorted(assignment.pin for assignment in assigned.values()))
        if grounding:
            return f"{pins} are both grounded and required unconnected"
        return f"{pins} are required on an exact net but also required unconnected"

    if rule.topology == "common_net":
        fixed_nets = {assignment.net for assignment in assigned.values()}
        if rule.net is not None:
            fixed_nets.add(rule.net)
        if len(fixed_nets) > 1:
            if grounding:
                return (
                    "one common-net rule overlaps pins assigned to different exact grounding nets"
                )
            return "one common-net rule overlaps pins assigned to different exact nets"

    if rule.topology == "separate_nets":
        pin_by_net: dict[str, str] = {}
        for assignment in assigned.values():
            previous = pin_by_net.get(assignment.net)
            if previous is not None:
                if grounding:
                    return (
                        f"{previous} and {assignment.pin} must be separate but grounding "
                        f"assigns both to {assignment.net!r}"
                    )
                return (
                    f"{previous} and {assignment.pin} must be separate but both are assigned "
                    f"to {assignment.net!r}"
                )
            pin_by_net[assignment.net] = assignment.pin
    return None


def _raise_conflict(rule: PinRelationshipRule, label: str, reason: str) -> None:
    raise ValueError(f"{label} conflict for rule {rule.id!r}: {reason}.")
