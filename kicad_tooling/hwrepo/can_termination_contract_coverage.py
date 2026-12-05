"""Prompt for authored CAN termination coverage on visibly terminated buses."""

from __future__ import annotations

from .can_termination_coverage_models import CanTerminationContractCoverageContext
from .can_termination_heuristics import (
    CAN_TERMINATION_MAX_OHMS,
    CAN_TERMINATION_MIN_OHMS,
    CanSignalPair,
    recognized_can_signal_pairs,
)
from .can_termination_models import CanTerminationAnalysis
from .design_lint_can_termination_candidate_evidence import (
    CanTerminationContractCoverageCandidate,
    CanTerminationContractCoverageEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .resistor_paths import DirectResistor, direct_resistors

RULE_ID: DesignLintRuleId = "bus.can_termination_contract_coverage"


def _exact_bus_requirement(bus: CanSignalPair, analysis: CanTerminationAnalysis) -> bool:
    """Return whether one authored requirement covers this complete CAN pin pair."""
    high_pins = {pin.casefold() for pin in bus.high_pins}
    low_pins = {pin.casefold() for pin in bus.low_pins}
    return any(
        requirement.high_net.casefold() == bus.high_net.casefold()
        and requirement.low_net.casefold() == bus.low_net.casefold()
        and {pin.casefold() for pin in requirement.high_pins} == high_pins
        and {pin.casefold() for pin in requirement.low_pins} == low_pins
        for requirement in analysis.buses
    )


def _visible_terminations(
    bus: CanSignalPair, resistors: tuple[DirectResistor, ...]
) -> tuple[DirectResistor, ...]:
    """Select conventional fitted 108–132 Ω paths across this exact native net pair."""
    nets = {bus.high_net.casefold(), bus.low_net.casefold()}
    return tuple(
        sorted(
            (
                item
                for item in resistors
                if {item.first_net.casefold(), item.second_net.casefold()} == nets
                and CAN_TERMINATION_MIN_OHMS <= item.resistance_ohms <= CAN_TERMINATION_MAX_OHMS
            ),
            key=lambda item: (item.reference.casefold(), item.reference),
        )
    )


def can_termination_contract_coverage_candidates(
    observed: NetlistContract,
    coverage: CanTerminationContractCoverageContext | None,
) -> tuple[Candidate, ...]:
    """Ask for exact topology requirements when a likely local terminator is visible.

    An exact ordered CANH/CANL pair and complete endpoint-pin inventory resolves
    coverage even when the electrical contract has a separate topology failure.
    This check does not infer termination requirements or physical bus endpoints.
    """
    if coverage is None or coverage.status in {"NOT_APPLICABLE", "BLOCKED"}:
        return ()

    resistors = direct_resistors(observed)
    candidates: list[Candidate] = []
    for bus in recognized_can_signal_pairs(observed):
        terminations = _visible_terminations(bus, resistors)
        if not terminations:
            continue
        if coverage.analysis is not None and _exact_bus_requirement(bus, coverage.analysis):
            continue
        if coverage.status == "PENDING":
            decision_detail = (
                f"the configured CAN termination decision is pending: {coverage.decision_reason}"
            )
        elif coverage.status == "REQUIRED":
            decision_detail = (
                "the configured requirements do not uniquely cover these ordered nets and all "
                "assigned endpoint pins"
            )
        else:
            decision_detail = "no CAN termination requirements are configured"
        candidates.append(
            CanTerminationContractCoverageCandidate.from_source_evidence(
                source_evidence=CanTerminationContractCoverageEvidence(
                    bus=bus,
                    terminations=terminations,
                    coverage=coverage,
                ),
                subject=(
                    f"CANH {bus.high_net} / CANL {bus.low_net}: termination requirement coverage"
                ),
                message=(
                    "A fitted direct 108 Ω–132 Ω resistor path is visible across this recognized "
                    f"CANH/CANL pair ({', '.join(item.reference for item in terminations)}), but "
                    f"{decision_detail}. Review the intended direct, split, or external "
                    "termination topology and author the exact bus pins, or record an explicit "
                    "not-applicable decision. This REVIEW does not identify physical bus ends or "
                    "prove cable, placement, or assembled-copper behavior."
                ),
            )
        )
    return tuple(candidates)
