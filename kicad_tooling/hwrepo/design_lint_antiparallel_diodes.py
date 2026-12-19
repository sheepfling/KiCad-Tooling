"""Project opposed polarized-capacitor observations into review candidates."""

from dataclasses import dataclass, field

from .component_antiparallel_diodes import (
    AntiparallelDiodes,
    antiparallel_diodes,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.antiparallel_diodes"


def project_antiparallel_diodes(item: AntiparallelDiodes) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "references": item.references,
            "symbols": item.symbols,
            "anode_pins": item.anode_pins,
            "cathode_pins": item.cathode_pins,
            "first_anode_then_cathode_nets": item.nets,
            "terminal_net_assignments": (
                f"{item.anode_pins[0]}={item.nets[0]}",
                f"{item.cathode_pins[0]}={item.nets[1]}",
                f"{item.anode_pins[1]}={item.nets[1]}",
                f"{item.cathode_pins[1]}={item.nets[0]}",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class AntiparallelDiodesScan:
    observed: NetlistContract
    findings: frozenset[AntiparallelDiodes] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(antiparallel_diodes(observed)))


@dataclass(frozen=True, slots=True)
class AntiparallelDiodesCandidate(Candidate):
    source: AntiparallelDiodes
    scan: AntiparallelDiodesScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_antiparallel_diodes(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.references[0]} and {self.source.references[1]} are antiparallel"
        ):
            raise ValueError("Antiparallel diode candidate must match its native source")


def antiparallel_diode_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = AntiparallelDiodesScan(observed)
    return tuple(
        AntiparallelDiodesCandidate(
            RULE_ID,
            f"{item.references[0]} and {item.references[1]} are antiparallel",
            "Two fitted diodes span the same native nets with opposite A/K terminal "
            "assignments. Review the intended voltage direction and diode function. "
            "The topology alone does not establish actual voltage or a defect.",
            project_antiparallel_diodes(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.references)
    )
