"""Review nets shared exclusively by fitted internal power inputs."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_identity import connector_candidate_references
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.power_inputs_without_source_peer"


@dataclass(frozen=True, slots=True)
class PowerInputOnlyNet:
    net: str
    inputs: tuple[str, ...]
    nonphysical_peers: tuple[str, ...]


def power_input_only_nets(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputOnlyNet, ...]:
    """Find nets with at least two fitted internal power inputs and no other physical pin."""
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_connectors)
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    symbols = {ref.casefold(): symbol for ref, symbol in observed.component_symbols.items()}
    components = {ref.casefold() for ref in observed.components}
    inventory = {
        f"{ref}.{number}".casefold()
        for ref, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    types = {pin.casefold(): kind.casefold() for pin, kind in observed.pin_electrical_types.items()}
    assignments = netlist_pin_net_assignments(observed)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    open_pins = native_open_pins(observed)
    found: list[PowerInputOnlyNet] = []
    for net, pins in sorted(observed.nets.items()):
        if len({pin.casefold() for pin in pins}) != len(pins):
            continue
        inputs: list[str] = []
        nonphysical: list[str] = []
        for pin in sorted(pins):
            key = pin.casefold()
            ref = pin.rpartition(".")[0].casefold()
            symbol = symbols.get(ref)
            if ref in dnp or (symbol and symbol.casefold().startswith("power:")):
                nonphysical.append(pin)
                continue
            if (
                ref not in components
                or ref in connectors
                or symbol is None
                or key not in inventory
                or key in open_pins
                or len(assignments.get(key, ())) != 1
                or reliable.get(key) != net
                or types.get(key) != "power_in"
            ):
                break
            inputs.append(pin)
        else:
            if len(inputs) >= 2:
                found.append(PowerInputOnlyNet(net, tuple(inputs), tuple(nonphysical)))
    return tuple(found)


def project_power_input_only_net(source: PowerInputOnlyNet) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "net": (source.net,),
            "inputs": source.inputs,
            "nonphysical_peers": source.nonphysical_peers,
        },
    )


@dataclass(frozen=True, slots=True)
class PowerInputOnlyNetCandidate(Candidate):
    observed: NetlistContract
    declared_connectors: tuple[str, ...]
    source: PowerInputOnlyNet

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in power_input_only_nets(self.observed, self.declared_connectors):
            raise ValueError("Power-input group must match current native source")
        projection = project_power_input_only_net(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Power-input group fields must match source evidence")


def power_input_only_candidates(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputOnlyNetCandidate, ...]:
    return tuple(
        PowerInputOnlyNetCandidate(
            rule_id=RULE_ID,
            subject=f"{source.net}: power inputs share a net without another fitted endpoint",
            message=(
                "This net contains only fitted internal power inputs and nonphysical peers. "
                "Review its intended source or external connection. Native pin types do not "
                "establish supply intent or physical continuity."
            ),
            evidence=project_power_input_only_net(source).evidence,
            observed=observed,
            declared_connectors=declared_connectors,
            source=source,
        )
        for source in power_input_only_nets(observed, declared_connectors)
    )
