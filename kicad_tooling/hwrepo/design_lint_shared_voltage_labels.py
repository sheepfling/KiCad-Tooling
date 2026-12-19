"""Project native shared supply label evidence into review candidates."""

from dataclasses import dataclass, field

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .power_shared_voltage_labels import SharedSupplyVoltageLabels, shared_supply_voltage_labels

RULE_ID = "power.shared_net_distinct_voltage_labels"


def project_shared_voltage_labels(source: SharedSupplyVoltageLabels) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "net": (source.net,),
            "contacts": tuple(
                f"{pin}: {function} = {value} V" for pin, function, value in source.contacts
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class SharedVoltageLabelScan:
    observed: NetlistContract
    findings: tuple[SharedSupplyVoltageLabels, ...] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", shared_supply_voltage_labels(observed))


@dataclass(frozen=True, slots=True)
class SharedVoltageLabelCandidate(Candidate):
    source: SharedSupplyVoltageLabels
    scan: SharedVoltageLabelScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_shared_voltage_labels(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.net}: distinct native voltage labels"
        ):
            raise ValueError("Shared voltage labels must match the native source")


def shared_voltage_label_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = SharedVoltageLabelScan(observed)
    return tuple(
        SharedVoltageLabelCandidate(
            RULE_ID,
            f"{source.net}: distinct native voltage labels",
            "Native supply pin functions name different nominal voltages on one opaque net. "
            "Review the pinout and intended rail. Labels do not establish actual voltage.",
            project_shared_voltage_labels(source).evidence,
            source,
            scan,
        )
        for source in scan.findings
    )
