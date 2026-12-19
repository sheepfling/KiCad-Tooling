"""Review internal power inputs assigned only to nonphysical peers."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_identity import connector_candidate_references
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.power_input_without_physical_peer"


@dataclass(frozen=True, slots=True)
class PowerInputSingleton:
    """One native power input and its assigned net without a fitted physical peer."""

    pin: str
    net: str
    nonphysical_peers: tuple[str, ...]


def power_input_singletons(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputSingleton, ...]:
    """Find assigned internal power inputs with no known fitted physical peer."""
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_connectors)
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    symbols = {ref.casefold(): symbol for ref, symbol in observed.component_symbols.items()}
    inventory = {
        f"{ref}.{number}".casefold()
        for ref, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    components = {ref.casefold() for ref in observed.components}
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    found: list[PowerInputSingleton] = []
    for pin, electrical_type in sorted(observed.pin_electrical_types.items()):
        reference = pin.rpartition(".")[0].casefold()
        key = pin.casefold()
        symbol = symbols.get(reference)
        nets = assignments.get(key, ())
        if (
            electrical_type.casefold() != "power_in"
            or reference in dnp | connectors
            or reference not in components
            or symbol is None
            or symbol.casefold().startswith("power:")
            or key not in inventory
            or key in open_pins
            or len(nets) != 1
            or reliable.get(key) != nets[0]
        ):
            continue
        net = next(iter(nets))
        peers = tuple(sorted(p for p in observed.nets[net] if p.casefold() != key))
        physical = False
        uncertain = False
        for peer in peers:
            peer_ref = peer.rpartition(".")[0].casefold()
            peer_symbol = symbols.get(peer_ref)
            if peer_ref in dnp or (peer_symbol and peer_symbol.casefold().startswith("power:")):
                continue
            if (
                peer_ref not in components
                or peer_symbol is None
                or peer.casefold() not in inventory
                or peer.casefold() in open_pins
                or reliable.get(peer.casefold()) != net
            ):
                uncertain = True
            else:
                physical = True
        if not physical and not uncertain:
            found.append(PowerInputSingleton(pin, net, peers))
    return tuple(found)


def project_power_input_singleton(source: PowerInputSingleton) -> CandidateEvidenceProjection:
    """Project the native assignment and its nonphysical peers."""
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "pin": (source.pin,),
            "net": (source.net,),
            "nonphysical_peers": source.nonphysical_peers,
        },
    )


@dataclass(frozen=True, slots=True)
class PowerInputSingletonCandidate(Candidate):
    """Retain the exact native scan that produced this candidate."""

    observed: NetlistContract
    declared_connectors: tuple[str, ...]
    source: PowerInputSingleton

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in power_input_singletons(self.observed, self.declared_connectors):
            raise ValueError("Power input singleton must match current native source")
        projection = project_power_input_singleton(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Power input singleton fields must match source evidence")


def power_input_singleton_candidates(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputSingletonCandidate, ...]:
    """Request review of assigned inputs lacking a fitted physical peer."""
    return tuple(
        PowerInputSingletonCandidate(
            rule_id=RULE_ID,
            subject=f"{source.pin}: power input has no fitted physical peer on {source.net}",
            message=(
                "The native power-input pin has a net assignment but no other known fitted "
                "physical pin on that net. Power symbols and DNP parts do not count. "
                "Review external supply, intentional isolation, and the intended connection."
            ),
            evidence=project_power_input_singleton(source).evidence,
            observed=observed,
            declared_connectors=declared_connectors,
            source=source,
        )
        for source in power_input_singletons(observed, declared_connectors)
    )
