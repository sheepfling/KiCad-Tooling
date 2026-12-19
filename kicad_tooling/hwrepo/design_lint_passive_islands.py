"""Project isolated passive observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .two_pin_passive_inventory import PassiveTerminalInventory
from .two_pin_passive_island import isolated_passive_net_pairs

RULE_ID = "component.two_pin_passive_island"


def project_passive_island(item: PassiveTerminalInventory) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "symbol": (item.symbol,),
            "value": (item.value,),
            "pins": item.pins,
            "terminal_nets": tuple(net for net in item.nets if net is not None),
        },
    )


@dataclass(frozen=True, slots=True)
class PassiveIslandScan:
    observed: NetlistContract
    findings: frozenset[PassiveTerminalInventory] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(isolated_passive_net_pairs(observed)))


@dataclass(frozen=True, slots=True)
class PassiveIslandCandidate(Candidate):
    source: PassiveTerminalInventory
    scan: PassiveIslandScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_passive_island(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: passive terminals occupy singleton nets"
        ):
            raise ValueError("Isolated passive candidate must match its native source")


def passive_island_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = PassiveIslandScan(observed)
    return tuple(
        PassiveIslandCandidate(
            RULE_ID,
            f"{item.reference}: passive terminals occupy singleton nets",
            "Each passive terminal is alone on a distinct native net. Review the intended "
            "connections or intentional isolation.",
            project_passive_island(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
