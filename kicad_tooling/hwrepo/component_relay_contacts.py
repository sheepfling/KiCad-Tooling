"""Review common and switched contacts joined on a generic SPDT relay."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.relay_contact_bypassed"


@dataclass(frozen=True, slots=True)
class RelayContactJoin:
    reference: str
    symbol: str
    net: str
    common_pin: str
    switched_pins: tuple[str, ...]


def relay_contact_joins(observed: NetlistContract) -> tuple[RelayContactJoin, ...]:
    """Find direct native joins from common 11 to throw 12 or 14."""
    fitted = set(observed.components) - set(observed.dnp_components)
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    joins: list[RelayContactJoin] = []
    for ref, symbol in sorted(observed.component_symbols.items()):
        if ref not in fitted or symbol.casefold() != "relay:relay_spdt":
            continue
        numbers = observed.component_pin_numbers.get(ref, ())
        if len(numbers) != 5 or set(numbers) != {"A1", "A2", "11", "12", "14"}:
            continue
        common = assignments.get(f"{ref}.11".casefold(), ())
        if len(common) != 1 or f"{ref}.11".casefold() in open_pins:
            continue
        switched = tuple(
            f"{ref}.{number}"
            for number in ("12", "14")
            if f"{ref}.{number}".casefold() not in open_pins
            if assignments.get(f"{ref}.{number}".casefold(), ()) == common
        )
        if switched:
            joins.append(RelayContactJoin(ref, symbol, common[0], f"{ref}.11", switched))
    return tuple(joins)


def project_relay_contact_join(source: RelayContactJoin) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "reference": (source.reference,),
            "symbol": (source.symbol,),
            "net": (source.net,),
            "common_pin": (source.common_pin,),
            "switched_pins": source.switched_pins,
        },
    )


@dataclass(frozen=True, slots=True)
class RelayContactCandidate(Candidate):
    observed: NetlistContract
    source: RelayContactJoin

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in relay_contact_joins(self.observed):
            raise ValueError("Relay contact join must match native source")
        projection = project_relay_contact_join(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Relay contact fields must match source evidence")


def relay_contact_candidates(observed: NetlistContract) -> tuple[RelayContactCandidate, ...]:
    return tuple(
        RelayContactCandidate(
            rule_id=RULE_ID,
            subject=f"{source.reference}: relay common and throw share {source.net}",
            message=(
                "The common and switched contact share a schematic net, bypassing that "
                "contact. Review whether this connection is intentional. External wiring "
                "and PCB continuity are not checked."
            ),
            evidence=project_relay_contact_join(source).evidence,
            observed=observed,
            source=source,
        )
        for source in relay_contact_joins(observed)
    )
