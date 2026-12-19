"""Project capacitor rail bridge observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_capacitor_rail_bridges import (
    CapacitorRailBridge,
    capacitor_rail_bridges,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .passive_terminal_evidence import passive_terminal_assignments

RULE_ID = "component.capacitor_rail_bridge"


def project_capacitor_rail_bridge(
    item: CapacitorRailBridge,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "symbol": (item.symbol,),
            "value": (item.value,),
            "pins": item.pins,
            "terminal_nets": item.nets,
            "terminal_net_assignments": passive_terminal_assignments(item.pins, item.nets),
            "nominal_voltages_v": tuple(str(v) for v in item.nominal_voltages),
        },
    )


@dataclass(frozen=True, slots=True)
class CapacitorRailBridgeScan:
    observed: NetlistContract
    findings: frozenset[CapacitorRailBridge] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(capacitor_rail_bridges(observed)))


@dataclass(frozen=True, slots=True)
class CapacitorRailBridgeCandidate(Candidate):
    source: CapacitorRailBridge
    scan: CapacitorRailBridgeScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_capacitor_rail_bridge(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: capacitor spans distinct voltage labels"
        ):
            raise ValueError("Capacitor rail bridge candidate must match its native source")


def capacitor_rail_bridge_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = CapacitorRailBridgeScan(observed)
    return tuple(
        CapacitorRailBridgeCandidate(
            RULE_ID,
            f"{item.reference}: capacitor spans distinct voltage labels",
            "A fitted capacitor joins distinct voltage-labelled nets. Review the intended "
            "rail connection or population option.",
            project_capacitor_rail_bridge(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
