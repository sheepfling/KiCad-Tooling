"""Review supported relay coils without a visible direct suppression diode."""

from __future__ import annotations

from dataclasses import dataclass

from .component_diode_symbols import diode_terminal_numbers
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.relay_coil_without_direct_diode"


@dataclass(frozen=True, slots=True)
class RelayCoilObservation:
    reference: str
    symbol: str
    coil_pins: tuple[str, str]
    coil_nets: tuple[str, str]


def relay_coils_without_direct_diode(observed: NetlistContract) -> tuple[RelayCoilObservation, ...]:
    """Find complete generic SPDT coils lacking a fitted direct A/K diode path."""
    fitted = set(observed.components) - set(observed.dnp_components)
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    diode_pairs: set[frozenset[str]] = set()
    for ref, symbol in observed.component_symbols.items():
        if ref not in fitted:
            continue
        roles = diode_terminal_numbers(
            ref, symbol, observed.component_pin_numbers.get(ref, ()), observed.pin_functions
        )
        if roles is None:
            continue
        if {f"{ref}.{roles.anode}".casefold(), f"{ref}.{roles.cathode}".casefold()} & open_pins:
            continue
        a = assignments.get(f"{ref}.{roles.anode}".casefold(), ())
        k = assignments.get(f"{ref}.{roles.cathode}".casefold(), ())
        if len(a) == len(k) == 1 and a[0] != k[0]:
            diode_pairs.add(frozenset((a[0], k[0])))

    findings: list[RelayCoilObservation] = []
    for ref, symbol in sorted(observed.component_symbols.items()):
        if ref not in fitted or symbol.casefold() != "relay:relay_spdt":
            continue
        numbers = observed.component_pin_numbers.get(ref, ())
        if len(numbers) != 5 or set(numbers) != {"A1", "A2", "11", "12", "14"}:
            continue
        if {f"{ref}.A1".casefold(), f"{ref}.A2".casefold()} & open_pins:
            continue
        first = assignments.get(f"{ref}.A1".casefold(), ())
        second = assignments.get(f"{ref}.A2".casefold(), ())
        if len(first) != 1 or len(second) != 1 or first[0] == second[0]:
            continue
        if frozenset((first[0], second[0])) not in diode_pairs:
            findings.append(
                RelayCoilObservation(ref, symbol, (f"{ref}.A1", f"{ref}.A2"), (first[0], second[0]))
            )
    return tuple(findings)


def project_relay_coil(source: RelayCoilObservation) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "reference": (source.reference,),
            "symbol": (source.symbol,),
            "coil_pins": source.coil_pins,
            "coil_nets": source.coil_nets,
        },
    )


@dataclass(frozen=True, slots=True)
class RelayCoilCandidate(Candidate):
    observed: NetlistContract
    source: RelayCoilObservation

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in relay_coils_without_direct_diode(self.observed):
            raise ValueError("Relay coil must match native source")
        projection = project_relay_coil(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Relay coil fields must match source evidence")


def relay_coil_candidates(observed: NetlistContract) -> tuple[RelayCoilCandidate, ...]:
    return tuple(
        RelayCoilCandidate(
            rule_id=RULE_ID,
            subject=f"{source.reference}: relay coil lacks a visible direct diode",
            message=(
                "No supported fitted diode directly spans the coil nets. Review suppression "
                "and driver protection. Integrated clamps, TVS devices, and other suppression "
                "paths may be intentional. Diode orientation and ratings are not checked here."
            ),
            evidence=project_relay_coil(source).evidence,
            observed=observed,
            source=source,
        )
        for source in relay_coils_without_direct_diode(observed)
    )
