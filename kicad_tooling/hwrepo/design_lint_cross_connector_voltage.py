"""Project equal-voltage connector inputs into source-bound review candidates."""

from dataclasses import dataclass, field

from .connector_cross_voltage_inputs import (
    CrossConnectorVoltageInputs,
    cross_connector_voltage_inputs,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "connector.cross_interface_equal_voltage_inputs"


def project_cross_connector_voltage(
    item: CrossConnectorVoltageInputs,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "nominal_voltage_v": (str(item.voltage),),
            "contacts": tuple(f"{pin}={net} [{symbol}]" for pin, net, symbol in item.contacts),
        },
    )


@dataclass(frozen=True, slots=True)
class CrossConnectorVoltageScan:
    observed: NetlistContract
    declared_references: tuple[str, ...] = ()
    findings: frozenset[CrossConnectorVoltageInputs] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(
            self,
            "findings",
            frozenset(cross_connector_voltage_inputs(observed, self.declared_references)),
        )


@dataclass(frozen=True, slots=True)
class CrossConnectorVoltageCandidate(Candidate):
    source: CrossConnectorVoltageInputs
    scan: CrossConnectorVoltageScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_cross_connector_voltage(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"Connector inputs labelled {self.source.voltage} V span nets"
        ):
            raise ValueError("Cross-connector voltage candidate must match its native source")


def cross_connector_voltage_candidates(
    observed: NetlistContract, declared_references: tuple[str, ...] = ()
) -> tuple[Candidate, ...]:
    scan = CrossConnectorVoltageScan(observed, declared_references)
    return tuple(
        CrossConnectorVoltageCandidate(
            RULE_ID,
            f"Connector inputs labelled {item.voltage} V span nets",
            "Unlike fitted connectors have named supply contacts on separate nets with equal "
            "nominal voltage labels. Review shared supply, filtering, independent sources "
            "and isolation requirements before changing connections.",
            project_cross_connector_voltage(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: (item.voltage, item.contacts))
    )
