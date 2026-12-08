"""Cross-check schematic grounding and pin-relationship requirements."""

from __future__ import annotations

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .grounding_models import GroundingAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis, PinRelationshipRule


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
    for rule in pin_connectivity.rules:
        _validate_rule_against_grounding(rule, grounding_nets)


def _validate_rule_against_grounding(
    rule: PinRelationshipRule,
    grounding_nets: dict[str, tuple[str, str]],
) -> None:
    assigned = {
        pin.casefold(): grounding_nets[pin.casefold()]
        for pin in rule.pins
        if pin.casefold() in grounding_nets
    }
    if rule.topology == "unconnected" and assigned:
        pins = ", ".join(sorted(item[0] for item in assigned.values()))
        _raise_conflict(rule, f"{pins} are both grounded and required unconnected")

    if rule.topology == "common_net":
        fixed_nets = {net for _, net in assigned.values()}
        if rule.net is not None:
            fixed_nets.add(rule.net)
        if len(fixed_nets) > 1:
            _raise_conflict(
                rule,
                "one common-net rule overlaps pins assigned to different exact grounding nets",
            )

    if rule.topology == "separate_nets":
        pin_by_net: dict[str, str] = {}
        for pin, net in assigned.values():
            previous = pin_by_net.get(net)
            if previous is not None:
                _raise_conflict(
                    rule,
                    f"{previous} and {pin} must be separate but grounding assigns both to {net!r}",
                )
            pin_by_net[net] = pin


def _raise_conflict(rule: PinRelationshipRule, reason: str) -> None:
    raise ValueError(
        f"Grounding and pin-connectivity requirements conflict for rule {rule.id!r}: {reason}."
    )
