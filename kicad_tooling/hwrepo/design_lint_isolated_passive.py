"""Project isolated passive observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .two_pin_passive_inventory import PassiveTerminalInventory
from .two_pin_passive_isolated import isolated_two_pin_passives

RULE_ID = "component.two_pin_passive_isolated"


def project_isolated_passive(item: PassiveTerminalInventory) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "symbol": (item.symbol,),
            "value": (item.value,),
            "pins": item.pins,
            "terminal_states": item.states,
        },
    )


@dataclass(frozen=True, slots=True)
class IsolatedPassiveScan:
    observed: NetlistContract
    findings: frozenset[PassiveTerminalInventory] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(isolated_two_pin_passives(observed)))


@dataclass(frozen=True, slots=True)
class IsolatedPassiveCandidate(Candidate):
    source: PassiveTerminalInventory
    scan: IsolatedPassiveScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_isolated_passive(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: both passive terminals are open"
        ):
            raise ValueError("Isolated passive candidate must match its native source")


def isolated_passive_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = IsolatedPassiveScan(observed)
    return tuple(
        IsolatedPassiveCandidate(
            RULE_ID,
            f"{item.reference}: both passive terminals are open",
            "Neither fitted passive terminal has a connected native net. Review the intended "
            "connection or intentional open state.",
            project_isolated_passive(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
