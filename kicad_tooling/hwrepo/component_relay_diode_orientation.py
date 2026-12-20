"""Review reversed direct diodes across supported relay coils on ordered rails."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .component_diode_symbols import diode_terminal_numbers
from .component_rail_potentials import (
    fitted_rail_assignments,
    named_net_potential,
    potential_is_lower,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID = "component.relay_suppression_diode_reversed"


@dataclass(frozen=True, slots=True)
class RelayDiodeOrientation:
    relay: str
    diode: str
    anode: str
    cathode: str
    anode_net: str
    cathode_net: str


def reversed_relay_diodes(observed: NetlistContract) -> tuple[RelayDiodeOrientation, ...]:
    """Find direct supported diodes with anode above cathode on ordered named rails."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    fitted = {ref.casefold() for ref in observed.components} - {
        ref.casefold() for ref in observed.dnp_components
    }
    assignments = fitted_rail_assignments(observed)
    functions = casefolded_unique_index(observed.pin_functions)
    coils: dict[frozenset[str], list[str]] = {}
    for ref, symbol in observed.component_symbols.items():
        if (
            symbols.get(ref.casefold()) != symbol
            or ref.casefold() not in fitted
            or symbol.casefold() != "relay:relay_spdt"
        ):
            continue
        numbers = inventories.get(ref.casefold(), ())
        if len(numbers) != 5 or set(numbers) != {"A1", "A2", "11", "12", "14"}:
            continue
        a = assignments.get(f"{ref}.A1".casefold(), ())
        b = assignments.get(f"{ref}.A2".casefold(), ())
        if len(a) == len(b) == 1 and a[0] != b[0]:
            coils.setdefault(frozenset((a[0], b[0])), []).append(ref)
    findings: list[RelayDiodeOrientation] = []
    for ref, symbol in sorted(observed.component_symbols.items()):
        if symbols.get(ref.casefold()) != symbol or ref.casefold() not in fitted:
            continue
        roles = diode_terminal_numbers(
            ref, symbol, inventories.get(ref.casefold(), ()), observed.pin_functions
        )
        if roles is None:
            continue
        anode, cathode = f"{ref}.{roles.anode}", f"{ref}.{roles.cathode}"
        a = assignments.get(anode.casefold(), ())
        k = assignments.get(cathode.casefold(), ())
        if len(a) != 1 or len(k) != 1 or a[0] == k[0]:
            continue
        relays = coils.get(frozenset((a[0], k[0])), ())
        if not relays:
            continue
        ap = named_net_potential(
            a[0],
            tuple(pin for pin in observed.nets[a[0]] if assignments.get(pin.casefold()) == (a[0],)),
            functions,
        )
        kp = named_net_potential(
            k[0],
            tuple(pin for pin in observed.nets[k[0]] if assignments.get(pin.casefold()) == (k[0],)),
            functions,
        )
        if ap is None or kp is None or not potential_is_lower(kp, ap):
            continue
        for relay in sorted(relays):
            findings.append(RelayDiodeOrientation(relay, ref, anode, cathode, a[0], k[0]))
    return tuple(findings)


def project_relay_diode(source: RelayDiodeOrientation) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "relay": (source.relay,),
            "diode": (source.diode,),
            "anode": (source.anode,),
            "cathode": (source.cathode,),
            "anode_net": (source.anode_net,),
            "cathode_net": (source.cathode_net,),
        },
    )


@dataclass(frozen=True, slots=True)
class RelayDiodeCandidate(Candidate):
    observed: NetlistContract
    source: RelayDiodeOrientation

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in reversed_relay_diodes(self.observed):
            raise ValueError("Relay diode orientation must match native source")
        projection = project_relay_diode(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Relay diode fields must match source evidence")


def relay_diode_candidates(observed: NetlistContract) -> tuple[RelayDiodeCandidate, ...]:
    return tuple(
        RelayDiodeCandidate(
            rule_id=RULE_ID,
            subject=f"{source.relay}: {source.diode} anode on higher named rail",
            message=(
                "The direct diode across this coil has its anode on the higher named rail. "
                "Review the intended drive polarity and suppression arrangement. Named rails "
                "do not establish actual operating voltages or diode ratings."
            ),
            evidence=project_relay_diode(source).evidence,
            observed=observed,
            source=source,
        )
        for source in reversed_relay_diodes(observed)
    )
