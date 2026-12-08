"""Cross-check schematic grounding and pin-relationship requirements."""

from __future__ import annotations

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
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

    grounding_nets = {
        pin.casefold(): (pin, domain.net) for domain in grounding.domains for pin in domain.pins
    }
    _validate_rules_against_exact_nets(
        pin_connectivity,
        grounding_nets,
        "Grounding and pin-connectivity requirements",
        grounding=True,
    )


def validate_power_pin_relationship_consistency(
    power: PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> None:
    """Reject pin rules that contradict mandatory authored power endpoints."""
    if not isinstance(power, PowerConnectivityAnalysis) or not isinstance(
        pin_connectivity, PinConnectivityAnalysis
    ):
        return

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
