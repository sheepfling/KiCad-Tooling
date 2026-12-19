"""Project ferrite ground bridge observations into source-validated review candidates."""

from dataclasses import dataclass, field

from .component_ferrite_ground_bridges import FerriteGroundBridge, ferrite_ground_bridges
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .passive_terminal_evidence import passive_terminal_assignments

RULE_ID = "component.ferrite_ground_bridge"


def project_ferrite_ground_bridge(item: FerriteGroundBridge) -> CandidateEvidenceProjection:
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
class FerriteGroundBridgeScan:
    observed: NetlistContract
    findings: frozenset[FerriteGroundBridge] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(ferrite_ground_bridges(observed)))


@dataclass(frozen=True, slots=True)
class FerriteGroundBridgeCandidate(Candidate):
    source: FerriteGroundBridge
    scan: FerriteGroundBridgeScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_ferrite_ground_bridge(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.reference}: ferrite spans a voltage label and ground"
        ):
            raise ValueError("Ferrite ground bridge candidate must match its native source")


def ferrite_ground_bridge_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = FerriteGroundBridgeScan(observed)
    return tuple(
        FerriteGroundBridgeCandidate(
            RULE_ID,
            f"{item.reference}: ferrite spans a voltage label and ground",
            "A fitted ferrite bead joins a voltage-labelled net and ground. Review the intended "
            "rail connection or population option.",
            project_ferrite_ground_bridge(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.reference.casefold())
    )
