"""Project fuse ground bridge observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_fuse_ground_bridges import FuseGroundBridge, fuse_ground_bridges
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .passive_terminal_evidence import passive_terminal_assignments

RULE_ID = "component.fuse_ground_bridge"


def project_fuse_ground_bridge(item: FuseGroundBridge) -> CandidateEvidenceProjection:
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
class FuseGroundBridgeScan:
    observed: NetlistContract
    findings: frozenset[FuseGroundBridge] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(fuse_ground_bridges(observed)))


@dataclass(frozen=True, slots=True)
class FuseGroundBridgeCandidate(Candidate):
    source: FuseGroundBridge
    scan: FuseGroundBridgeScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_fuse_ground_bridge(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: fuse spans a voltage label and ground"
        ):
            raise ValueError("Fuse ground bridge candidate must match its native source")


def fuse_ground_bridge_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = FuseGroundBridgeScan(observed)
    return tuple(
        FuseGroundBridgeCandidate(
            RULE_ID,
            f"{item.reference}: fuse spans a voltage label and ground",
            "A fitted fuse joins a voltage-labelled net and ground. Review the intended "
            "rail connection or population option.",
            project_fuse_ground_bridge(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
