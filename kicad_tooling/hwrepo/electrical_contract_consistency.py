"""Cross-check authored electrical analysis requirements for contradictions."""

from __future__ import annotations

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentVoltageRatingAnalysis,
)
from .connector_contact_rating_models import ConnectorContactRatingAnalysis
from .grounding_models import GroundingAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis, PinRelationshipRule
from .power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)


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
    mandatory_nets, optional_groups = _power_connectivity_endpoint_assignments(power)
    for pin_key, (pin, power_net) in mandatory_nets.items():
        grounding_assignment = grounding_nets.get(pin_key)
        if grounding_assignment is not None and grounding_assignment[1] != power_net:
            _raise_grounding_power_conflict(pin, grounding_assignment[1], power_net)

    for group, power_net in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in group.endpoints:
            conflicts = _endpoint_grounding_conflicts(grounding_nets, endpoint, power_net)
            if not conflicts:
                break
            blocked_alternatives.append(f"{endpoint.id!r}: {', '.join(conflicts)}")
        else:
            raise ValueError(
                "Grounding and power-connectivity requirements conflict for source group "
                f"{group.id!r}: every alternative endpoint conflicts; "
                f"{'; '.join(blocked_alternatives)}."
            )


def validate_rating_connectivity_consistency(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    voltage_ratings: (
        ComponentVoltageRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ),
    power_ratings: (ComponentPowerRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None),
    connector_contact_ratings: (
        ConnectorContactRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ),
) -> None:
    """Reject authored pin/net requirements that contradict grounding or power maps."""
    assignments: dict[str, tuple[str, str, str]] = {}
    for label, analysis in (
        ("component voltage rating", voltage_ratings),
        ("component power rating", power_ratings),
    ):
        if not isinstance(analysis, (ComponentVoltageRatingAnalysis, ComponentPowerRatingAnalysis)):
            continue
        for requirement in analysis.requirements:
            for pin, net in zip(requirement.pins, requirement.nets, strict=True):
                _record_rating_assignment(
                    assignments,
                    pin,
                    net,
                    f"{label} {requirement.id!r}",
                )

    if isinstance(connector_contact_ratings, ConnectorContactRatingAnalysis):
        for requirement in connector_contact_ratings.requirements:
            for contact in requirement.contacts:
                pin = f"{requirement.reference}.{contact.pin_number}"
                _record_rating_assignment(
                    assignments,
                    pin,
                    contact.expected_net,
                    f"connector contact rating {requirement.id!r}/{contact.id!r}",
                )

    if not assignments:
        return

    if isinstance(grounding, GroundingAnalysis):
        ground_nets = _grounding_net_assignments(grounding)
        for pin_key, (pin, rating_net, rating_source) in assignments.items():
            ground_assignment = ground_nets.get(pin_key)
            if ground_assignment is not None and ground_assignment[1] != rating_net:
                raise ValueError(
                    "Rating and grounding requirements conflict for pin "
                    f"{pin!r}: {rating_source} assigns {rating_net!r}, while grounding "
                    f"assigns {ground_assignment[1]!r}."
                )

    if not isinstance(power, PowerConnectivityAnalysis):
        return

    mandatory_nets, optional_groups = _power_connectivity_endpoint_assignments(power)
    for pin_key, (pin, power_net) in mandatory_nets.items():
        rating_assignment = assignments.get(pin_key)
        if rating_assignment is not None and rating_assignment[1] != power_net:
            raise ValueError(
                "Rating and power-connectivity requirements conflict for pin "
                f"{pin!r}: {rating_assignment[2]} assigns {rating_assignment[1]!r}, "
                f"while the power map assigns {power_net!r}."
            )

    for group, power_net in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in group.endpoints:
            conflicts = [
                f"{pin} is rated on {rating_assignment[1]!r} but mapped to {power_net!r}"
                for pin in endpoint.pins
                if (rating_assignment := assignments.get(pin.casefold())) is not None
                and rating_assignment[1] != power_net
            ]
            if not conflicts:
                break
            blocked_alternatives.append(f"{endpoint.id!r}: {', '.join(conflicts)}")
        else:
            raise ValueError(
                "Rating and power-connectivity requirements conflict for source "
                f"group {group.id!r}: every alternative endpoint conflicts; "
                f"{'; '.join(blocked_alternatives)}."
            )


def _record_rating_assignment(
    assignments: dict[str, tuple[str, str, str]],
    pin: str,
    net: str,
    source: str,
) -> None:
    """Store one exact authored pin/net pair or report its conflicting source."""
    current = (pin, net, source)
    previous = assignments.get(pin.casefold())
    if previous is not None and previous[1] != net:
        raise ValueError(
            "Rating requirements conflict for pin "
            f"{pin!r}: {previous[2]} assigns {previous[1]!r}, while "
            f"{source} assigns {net!r}."
        )
    assignments[pin.casefold()] = current


def validate_power_pin_relationship_consistency(
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> None:
    """Reject pin rules that contradict mandatory authored power endpoints."""
    if not isinstance(power, PowerConnectivityAnalysis) or not isinstance(
        pin_connectivity, PinConnectivityAnalysis
    ):
        return

    mandatory_nets, optional_groups = _power_connectivity_endpoint_assignments(power)

    label = "Power-connectivity and pin-connectivity requirements"
    _validate_rules_against_exact_nets(pin_connectivity, mandatory_nets, label)
    for group, net in optional_groups:
        blocked_alternatives: list[str] = []
        for endpoint in group.endpoints:
            conflict = _first_rule_conflict(
                pin_connectivity.rules,
                {
                    **mandatory_nets,
                    **{pin.casefold(): (pin, net) for pin in endpoint.pins},
                },
            )
            if conflict is None:
                break
            rule, reason = conflict
            blocked_alternatives.append(
                f"{endpoint.id!r} conflicts with pin rule {rule.id!r}: {reason}"
            )
        else:
            details = "; ".join(blocked_alternatives)
            raise ValueError(
                f"{label} conflict for source group {group.id!r}: every alternative endpoint "
                f"conflicts; {details}."
            )


def _assign_endpoint(
    assignments: dict[str, tuple[str, str]], endpoint: PowerPinEndpointRequirement, net: str
) -> None:
    for pin in endpoint.pins:
        assignments[pin.casefold()] = (pin, net)


def _grounding_net_assignments(grounding: GroundingAnalysis) -> dict[str, tuple[str, str]]:
    return {
        pin.casefold(): (pin, domain.net) for domain in grounding.domains for pin in domain.pins
    }


def _power_connectivity_endpoint_assignments(
    power: PowerConnectivityAnalysis,
) -> tuple[dict[str, tuple[str, str]], list[tuple[PowerSourceGroupRequirement, str]]]:
    mandatory_nets: dict[str, tuple[str, str]] = {}
    optional_groups: list[tuple[PowerSourceGroupRequirement, str]] = []
    for rail in power.rails:
        for group in rail.source_groups:
            if group.selection == "all":
                for endpoint in group.endpoints:
                    _assign_endpoint(mandatory_nets, endpoint, rail.net)
            else:
                optional_groups.append((group, rail.net))
        for load in rail.loads:
            for endpoint in load.endpoints:
                _assign_endpoint(mandatory_nets, endpoint, rail.net)
    return mandatory_nets, optional_groups


def _endpoint_grounding_conflicts(
    grounding_nets: dict[str, tuple[str, str]],
    endpoint: PowerPinEndpointRequirement,
    power_net: str,
) -> list[str]:
    return [
        f"{pin} is grounded on {ground_net!r} but mapped to {power_net!r}"
        for pin in endpoint.pins
        if (assignment := grounding_nets.get(pin.casefold())) is not None
        and (ground_net := assignment[1]) != power_net
    ]


def _raise_grounding_power_conflict(pin: str, grounding_net: str, power_net: str) -> None:
    raise ValueError(
        "Grounding and power-connectivity requirements conflict for pin "
        f"{pin!r}: grounding assigns {grounding_net!r}, while the power map assigns "
        f"{power_net!r}."
    )


def _validate_rules_against_exact_nets(
    pin_connectivity: PinConnectivityAnalysis,
    assignments: dict[str, tuple[str, str]],
    label: str,
    *,
    grounding: bool = False,
) -> None:
    conflict = _first_rule_conflict(pin_connectivity.rules, assignments, grounding=grounding)
    if conflict is not None:
        rule, reason = conflict
        _raise_conflict(rule, label, reason)


def _first_rule_conflict(
    rules: tuple[PinRelationshipRule, ...],
    assignments: dict[str, tuple[str, str]],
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
    assignments: dict[str, tuple[str, str]],
    *,
    grounding: bool = False,
) -> str | None:
    assigned = {
        pin.casefold(): assignments[pin.casefold()]
        for pin in rule.pins
        if pin.casefold() in assignments
    }
    if rule.topology == "unconnected" and assigned:
        pins = ", ".join(sorted(item[0] for item in assigned.values()))
        if grounding:
            return f"{pins} are both grounded and required unconnected"
        return f"{pins} are required on an exact net but also required unconnected"

    if rule.topology == "common_net":
        fixed_nets = {net for _, net in assigned.values()}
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
        for pin, net in assigned.values():
            previous = pin_by_net.get(net)
            if previous is not None:
                if grounding:
                    return f"{previous} and {pin} must be separate but grounding assigns both to {net!r}"
                return f"{previous} and {pin} must be separate but both are assigned to {net!r}"
            pin_by_net[net] = pin
    return None


def _raise_conflict(rule: PinRelationshipRule, label: str, reason: str) -> None:
    raise ValueError(f"{label} conflict for rule {rule.id!r}: {reason}.")
