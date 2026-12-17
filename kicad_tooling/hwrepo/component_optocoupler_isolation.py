"""Review direct net joins across supported single-channel optocouplers."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments

RULE_ID = "component.optocoupler_sides_share_net"

# These exact single-channel symbols use 1/2 for the LED and 3/4 for the transistor.
# Do not generalize this pinout to other isolators or multi-channel devices.
_SUPPORTED = frozenset({"isolator:pc817", "isolator:ltv-817"})


@dataclass(frozen=True, slots=True)
class OptocouplerSideJoin:
    reference: str
    symbol: str
    net: str
    led_pins: tuple[str, ...]
    transistor_pins: tuple[str, ...]


def optocoupler_side_joins(observed: NetlistContract) -> tuple[OptocouplerSideJoin, ...]:
    """Find a unique native net shared by the two sides of a supported part."""
    dnp = {ref.casefold() for ref in observed.dnp_components}
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    joins: list[OptocouplerSideJoin] = []
    for reference, symbol in sorted(observed.component_symbols.items()):
        if (
            reference not in observed.components
            or reference.casefold() in dnp
            or symbol.casefold() not in _SUPPORTED
        ):
            continue
        numbers = observed.component_pin_numbers.get(reference, ())
        if len(numbers) != 4 or set(numbers) != {"1", "2", "3", "4"}:
            continue
        groups: dict[str, dict[str, list[str]]] = {}
        for number in numbers:
            pin = f"{reference}.{number}"
            nets = assignments.get(pin.casefold(), ())
            if len(nets) != 1 or pin.casefold() in open_pins:
                continue
            side = "led" if number in {"1", "2"} else "transistor"
            groups.setdefault(nets[0], {"led": [], "transistor": []})[side].append(pin)
        for net, sides in sorted(groups.items()):
            if sides["led"] and sides["transistor"]:
                joins.append(
                    OptocouplerSideJoin(
                        reference,
                        symbol,
                        net,
                        tuple(sorted(sides["led"])),
                        tuple(sorted(sides["transistor"])),
                    )
                )
    return tuple(joins)


def project_optocoupler_join(source: OptocouplerSideJoin) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "reference": (source.reference,),
            "symbol": (source.symbol,),
            "net": (source.net,),
            "led_pins": source.led_pins,
            "transistor_pins": source.transistor_pins,
        },
    )


@dataclass(frozen=True, slots=True)
class OptocouplerJoinCandidate(Candidate):
    observed: NetlistContract
    source: OptocouplerSideJoin

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.source not in optocoupler_side_joins(self.observed):
            raise ValueError("Optocoupler join must match native source")
        projection = project_optocoupler_join(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Optocoupler join fields must match source evidence")


def optocoupler_join_candidates(observed: NetlistContract) -> tuple[OptocouplerJoinCandidate, ...]:
    return tuple(
        OptocouplerJoinCandidate(
            rule_id=RULE_ID,
            subject=f"{source.reference}: optocoupler sides share {source.net}",
            message=(
                "The LED and transistor sides share a schematic net. Review whether the "
                "connection intentionally bridges the domains. This check does not establish "
                "isolation ratings or PCB clearance."
            ),
            evidence=project_optocoupler_join(source).evidence,
            observed=observed,
            source=source,
        )
        for source in optocoupler_side_joins(observed)
    )
