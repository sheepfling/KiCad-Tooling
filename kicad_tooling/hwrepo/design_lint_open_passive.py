"""Project open passive observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .two_pin_passive_open import OpenPassive, open_two_pin_passives

RULE_ID = "component.two_pin_passive_open"


def project_open_passive(item: OpenPassive) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "symbol": (item.symbol,),
            "value": (item.value,),
            "connected_pin": (item.connected_pin,),
            "connected_net": (item.connected_net,),
            "open_pin": (item.open_pin,),
            "open_state": (item.open_state,),
        },
    )


@dataclass(frozen=True, slots=True)
class OpenPassiveScan:
    observed: NetlistContract
    findings: frozenset[OpenPassive] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(open_two_pin_passives(observed)))


@dataclass(frozen=True, slots=True)
class OpenPassiveCandidate(Candidate):
    source: OpenPassive
    scan: OpenPassiveScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_open_passive(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: one passive terminal is open"
        ):
            raise ValueError("Open passive candidate must match its native source")


def open_passive_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = OpenPassiveScan(observed)
    return tuple(
        OpenPassiveCandidate(
            RULE_ID,
            f"{item.reference}: one passive terminal is open",
            "One fitted passive terminal has no connected native net. Review the intended "
            "connection or intentional open state.",
            project_open_passive(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
