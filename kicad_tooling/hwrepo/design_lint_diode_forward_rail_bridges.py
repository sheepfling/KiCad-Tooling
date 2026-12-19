"""Project diode forward rail bridge observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_diode_forward_rail_bridges import DiodeForwardRailBridge, diode_forward_rail_bridges
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "component.diode_forward_rail_bridge"


def project_diode_forward_rail_bridge(item: DiodeForwardRailBridge) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "symbol": (item.symbol,),
            "anode_pin": (item.anode,),
            "cathode_pin": (item.cathode,),
            "anode_net": (item.anode_net,),
            "cathode_net": (item.cathode_net,),
            "anode_voltage_v": (str(item.anode_voltage),),
            "cathode_voltage_v": (str(item.cathode_voltage),),
        },
    )


@dataclass(frozen=True, slots=True)
class DiodeForwardRailBridgeScan:
    observed: NetlistContract
    findings: frozenset[DiodeForwardRailBridge] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(diode_forward_rail_bridges(observed)))


@dataclass(frozen=True, slots=True)
class DiodeForwardRailBridgeCandidate(Candidate):
    source: DiodeForwardRailBridge
    scan: DiodeForwardRailBridgeScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_diode_forward_rail_bridge(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: diode faces forward across named rails"
        ):
            raise ValueError("Diode forward rail bridge candidate must match its native source")


def diode_forward_rail_bridge_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = DiodeForwardRailBridgeScan(observed)
    return tuple(
        DiodeForwardRailBridgeCandidate(
            RULE_ID,
            f"{item.reference}: diode faces forward across named rails",
            "A fitted diode has a higher labelled anode potential than cathode. Review the intended "
            "rail connection or population option.",
            project_diode_forward_rail_bridge(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
