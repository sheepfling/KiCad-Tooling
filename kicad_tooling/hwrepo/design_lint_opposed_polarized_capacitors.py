"""Project opposed polarized-capacitor observations into review candidates."""

from dataclasses import dataclass, field

from .component_opposed_polarized_capacitors import (
    OpposedPolarizedCapacitors,
    opposed_polarized_capacitors,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.opposed_polarized_capacitors"


def project_opposed_capacitors(item: OpposedPolarizedCapacitors) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "references": item.references,
            "symbols": item.symbols,
            "positive_pins": item.positive_pins,
            "negative_pins": item.negative_pins,
            "first_positive_then_negative_nets": item.nets,
            "terminal_net_assignments": (
                f"{item.positive_pins[0]}={item.nets[0]}",
                f"{item.negative_pins[0]}={item.nets[1]}",
                f"{item.positive_pins[1]}={item.nets[1]}",
                f"{item.negative_pins[1]}={item.nets[0]}",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class OpposedCapacitorsScan:
    observed: NetlistContract
    findings: frozenset[OpposedPolarizedCapacitors] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(opposed_polarized_capacitors(observed)))


@dataclass(frozen=True, slots=True)
class OpposedCapacitorsCandidate(Candidate):
    source: OpposedPolarizedCapacitors
    scan: OpposedCapacitorsScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_opposed_capacitors(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.references[0]} and {self.source.references[1]} have opposed polarity"
        ):
            raise ValueError("Opposed capacitor candidate must match its native source")


def opposed_capacitor_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = OpposedCapacitorsScan(observed)
    return tuple(
        OpposedCapacitorsCandidate(
            RULE_ID,
            f"{item.references[0]} and {item.references[1]} have opposed polarity",
            "Two fitted polarized capacitors span the same native nets with opposite terminal "
            "assignments. Review the intended voltage direction and capacitor technology. "
            "The topology alone does not establish actual voltage or a defect.",
            project_opposed_capacitors(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.references)
    )
