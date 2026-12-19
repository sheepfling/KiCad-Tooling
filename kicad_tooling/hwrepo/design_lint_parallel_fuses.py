"""Project parallel-fuse observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_parallel_fuses import ParallelFuses, parallel_fuses
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.parallel_fuses"


def project_parallel_fuses(item: ParallelFuses) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "references": item.references,
            "symbols": item.symbols,
            "first_pins": item.pins[0],
            "second_pins": item.pins[1],
            "nets": item.nets,
            "terminal_net_assignments": tuple(
                f"{pin}={net}"
                for pins, nets in zip(item.pins, (item.nets, item.second_nets), strict=True)
                for pin, net in zip(pins, nets, strict=True)
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class ParallelFusesScan:
    observed: NetlistContract
    findings: frozenset[ParallelFuses] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(parallel_fuses(observed)))


@dataclass(frozen=True, slots=True)
class ParallelFusesCandidate(Candidate):
    source: ParallelFuses
    scan: ParallelFusesScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_parallel_fuses(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.references[0]} and {self.source.references[1]} span the same nets"
        ):
            raise ValueError("Parallel fuse candidate must match its native source")


def parallel_fuse_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = ParallelFusesScan(observed)
    return tuple(
        ParallelFusesCandidate(
            RULE_ID,
            f"{item.references[0]} and {item.references[1]} span the same nets",
            "Two fitted fuses directly share both native nets. Review the intended protection "
            "and current sharing. Net assignments do not establish physical behavior.",
            project_parallel_fuses(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.references)
    )
