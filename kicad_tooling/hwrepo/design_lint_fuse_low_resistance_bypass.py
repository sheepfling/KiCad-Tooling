"""Project direct fuse bypass observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_fuse_low_resistance_bypass import (
    FuseLowResistanceBypass,
    fuse_low_resistance_bypasses,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.fuse_low_resistance_bypass"


def project_fuse_low_resistance_bypass(
    item: FuseLowResistanceBypass,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "fuse": (item.fuse, item.fuse_symbol),
            "link": (item.link, item.link_symbol, item.link_value),
            "nets": item.nets,
            "fuse_pins": item.fuse_pins,
            "link_pins": item.link_pins,
            "terminal_net_assignments": (
                f"{item.fuse_pins[0]}={item.nets[0]}",
                f"{item.fuse_pins[1]}={item.nets[1]}",
                f"{item.link_pins[0]}={item.link_nets[0]}",
                f"{item.link_pins[1]}={item.link_nets[1]}",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class FuseLowResistanceBypassScan:
    observed: NetlistContract
    findings: frozenset[FuseLowResistanceBypass] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(fuse_low_resistance_bypasses(observed)))


@dataclass(frozen=True, slots=True)
class FuseLowResistanceBypassCandidate(Candidate):
    source: FuseLowResistanceBypass
    scan: FuseLowResistanceBypassScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_fuse_low_resistance_bypass(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.fuse}: low-value link {self.source.link} spans fuse"
        ):
            raise ValueError("Fuse bypass candidate must match its native source")


def fuse_low_resistance_bypass_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = FuseLowResistanceBypassScan(observed)
    return tuple(
        FuseLowResistanceBypassCandidate(
            RULE_ID,
            f"{item.fuse}: low-value link {item.link} spans fuse",
            "A fitted low-value resistor spans the same nets as a fitted fuse. "
            "Review whether this bypass is intentional and whether protection remains effective.",
            project_fuse_low_resistance_bypass(item).evidence,
            item,
            scan,
        )
        for item in sorted(
            scan.findings, key=lambda item: (item.fuse.casefold(), item.link.casefold())
        )
    )
