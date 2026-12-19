"""Project opposed series diode observations into source-bound review candidates."""

from dataclasses import dataclass, field

from .component_opposed_series_diodes import OpposedSeriesDiodes, opposed_series_diodes
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.opposed_series_diodes"


def project_opposed_series_diodes(item: OpposedSeriesDiodes) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "references": item.references,
            "symbols": item.symbols,
            "junction_pins": item.junction_pins,
            "outer_pins": item.outer_pins,
            "junction_role": (item.junction_role,),
            "junction": (item.junction,),
            "outer_nets": item.outer_nets,
            "terminal_net_assignments": (
                f"{item.junction_pins[0]}={item.junction}",
                f"{item.junction_pins[1]}={item.junction}",
                f"{item.outer_pins[0]}={item.outer_nets[0]}",
                f"{item.outer_pins[1]}={item.outer_nets[1]}",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class OpposedSeriesDiodesScan:
    observed: NetlistContract
    findings: frozenset[OpposedSeriesDiodes] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(opposed_series_diodes(observed)))


@dataclass(frozen=True, slots=True)
class OpposedSeriesDiodesCandidate(Candidate):
    source: OpposedSeriesDiodes
    scan: OpposedSeriesDiodesScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_opposed_series_diodes(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.references[0]} and {self.source.references[1]} have opposed series roles"
        ):
            raise ValueError("Opposed series diode candidate must match its native source")


def opposed_series_diode_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = OpposedSeriesDiodesScan(observed)
    return tuple(
        OpposedSeriesDiodesCandidate(
            RULE_ID,
            f"{item.references[0]} and {item.references[1]} have opposed series roles",
            "Two fitted diodes share a private junction at like terminals and reach distinct "
            "outer nets. Review the intended bidirectional behavior and junction ownership. "
            "The topology alone does not establish a defect.",
            project_opposed_series_diodes(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.references)
    )
