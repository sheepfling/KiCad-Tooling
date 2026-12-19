"""Project direct fuse diode branches into source-bound review candidates."""

from dataclasses import dataclass, field

from .component_fuse_diode_bypass import FuseDiodeBypass, fuse_diode_bypasses
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .passive_terminal_evidence import passive_terminal_assignments

RULE_ID = "component.fuse_diode_bypass"


def project_fuse_diode_bypass(item: FuseDiodeBypass) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "fuse": (item.fuse, item.fuse_symbol),
            "diode": (item.diode, item.diode_symbol),
            "fuse_assignments": passive_terminal_assignments(item.fuse_pins, item.fuse_nets),
            "diode_assignments": (
                f"{item.anode}={item.anode_net}",
                f"{item.cathode}={item.cathode_net}",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class FuseDiodeBypassScan:
    observed: NetlistContract
    findings: frozenset[FuseDiodeBypass] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(fuse_diode_bypasses(observed)))


@dataclass(frozen=True, slots=True)
class FuseDiodeBypassCandidate(Candidate):
    source: FuseDiodeBypass
    scan: FuseDiodeBypassScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_fuse_diode_bypass(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.fuse} and {self.source.diode} share both nets"
        ):
            raise ValueError("Fuse diode bypass candidate must match its native source")


def fuse_diode_bypass_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = FuseDiodeBypassScan(observed)
    return tuple(
        FuseDiodeBypassCandidate(
            RULE_ID,
            f"{item.fuse} and {item.diode} share both nets",
            "A fitted diode directly spans a fuse. Review the intended conduction direction "
            "and protection behavior. This topology alone does not establish a fault.",
            project_fuse_diode_bypass(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: (item.fuse, item.diode))
    )
