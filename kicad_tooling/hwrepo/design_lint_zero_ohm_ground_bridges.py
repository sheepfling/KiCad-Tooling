"""Project zero-ohm ground bridge observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_zero_ohm_ground_bridges import zero_ohm_ground_bridges
from .component_zero_ohm_rail_bridges import ZeroOhmRailBridge
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .passive_terminal_evidence import passive_terminal_assignments

RULE_ID = "component.zero_ohm_ground_bridge"


def project_zero_ohm_ground_bridge(item: ZeroOhmRailBridge) -> CandidateEvidenceProjection:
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
class ZeroOhmGroundBridgeScan:
    observed: NetlistContract
    findings: frozenset[ZeroOhmRailBridge] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(zero_ohm_ground_bridges(observed)))


@dataclass(frozen=True, slots=True)
class ZeroOhmGroundBridgeCandidate(Candidate):
    source: ZeroOhmRailBridge
    scan: ZeroOhmGroundBridgeScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zero_ohm_ground_bridge(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.reference}: zero-ohm link spans a voltage label and ground"
        ):
            raise ValueError("Zero-ohm ground bridge candidate must match its native source")


def zero_ohm_ground_bridge_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = ZeroOhmGroundBridgeScan(observed)
    return tuple(
        ZeroOhmGroundBridgeCandidate(
            RULE_ID,
            f"{item.reference}: zero-ohm link spans a voltage label and ground",
            "A fitted zero-ohm link joins a voltage-labelled net and ground. Review the intended "
            "rail connection or population option.",
            project_zero_ohm_ground_bridge(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
