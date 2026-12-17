"""Review named supply inputs and outputs shorted on one fitted component."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_identity import connector_candidate_references
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.power_input_output_same_net"

# Restrict this check to explicit input/output functions on native power pins.
_INPUT = frozenset({"vin", "v in", "v_in", "input", "in"})
_OUTPUT = frozenset({"vout", "v out", "v_out", "output", "out"})


@dataclass(frozen=True, slots=True)
class PowerInputOutputNet:
    reference: str
    symbol: str
    net: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]


def power_input_output_nets(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputOutputNet, ...]:
    """Find exact native input/output role pairs on one component and one net."""
    excluded = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_connectors)
    }
    excluded.update(ref.casefold() for ref in observed.dnp_components)
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    found: list[PowerInputOutputNet] = []
    for reference, symbol in sorted(observed.component_symbols.items()):
        if (
            reference not in observed.components
            or reference.casefold() in excluded
            or symbol.casefold().startswith("power:")
        ):
            continue
        numbers = observed.component_pin_numbers.get(reference, ())
        if not numbers or len(set(numbers)) != len(numbers):
            continue
        groups: dict[str, dict[str, list[str]]] = {}
        for number in numbers:
            pin = f"{reference}.{number}"
            function = observed.pin_functions.get(pin, "").strip().casefold()
            kind = observed.pin_electrical_types.get(pin, "").casefold()
            role = (
                "input"
                if kind == "power_in" and function in _INPUT
                else ("output" if kind == "power_out" and function in _OUTPUT else None)
            )
            nets = assignments.get(pin.casefold(), ())
            if role is None or len(nets) != 1 or pin.casefold() in open_pins:
                continue
            groups.setdefault(nets[0], {"input": [], "output": []})[role].append(pin)
        for net, roles in sorted(groups.items()):
            if roles["input"] and roles["output"]:
                found.append(
                    PowerInputOutputNet(
                        reference,
                        symbol,
                        net,
                        tuple(sorted(roles["input"])),
                        tuple(sorted(roles["output"])),
                    )
                )
    return tuple(found)


def project_power_input_output(source: PowerInputOutputNet) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "reference": (source.reference,),
            "symbol": (source.symbol,),
            "net": (source.net,),
            "inputs": source.inputs,
            "outputs": source.outputs,
        },
    )


@dataclass(frozen=True, slots=True)
class PowerInputOutputCandidate(Candidate):
    observed: NetlistContract
    declared_connectors: tuple[str, ...]
    source: PowerInputOutputNet

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in power_input_output_nets(self.observed, self.declared_connectors):
            raise ValueError("Power input/output group must match native source")
        projection = project_power_input_output(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Power input/output fields must match source evidence")


def power_input_output_candidates(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[PowerInputOutputCandidate, ...]:
    return tuple(
        PowerInputOutputCandidate(
            rule_id=RULE_ID,
            subject=f"{source.reference}: named power input and output share {source.net}",
            message=(
                "Native power input and output functions on this component share one net. "
                "Review whether a bypass is intentional or the pinout or wiring needs correction."
            ),
            evidence=project_power_input_output(source).evidence,
            observed=observed,
            declared_connectors=declared_connectors,
            source=source,
        )
        for source in power_input_output_nets(observed, declared_connectors)
    )
