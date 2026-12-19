"""Project source-bound supply voltage label comparisons into lint candidates."""

from dataclasses import dataclass, field

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .power_pin_voltage_labels import SupplyVoltageLabelMismatch, supply_voltage_label_mismatches

RULE_ID = "power.named_supply_voltage_label_mismatch"


def project_supply_voltage_label(item: SupplyVoltageLabelMismatch) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "pin": (item.pin,),
            "native_function": (item.function,),
            "assigned_net": (item.net,),
            "pin_label_volts": (str(item.pin_voltage),),
            "net_label_volts": (str(item.net_voltage),),
        },
    )


@dataclass(frozen=True, slots=True)
class SupplyVoltageLabelScan:
    observed: NetlistContract
    findings: frozenset[SupplyVoltageLabelMismatch] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "findings", frozenset(supply_voltage_label_mismatches(observed)))


@dataclass(frozen=True, slots=True)
class SupplyVoltageLabelCandidate(Candidate):
    source: SupplyVoltageLabelMismatch
    scan: SupplyVoltageLabelScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_supply_voltage_label(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.pin}: {self.source.function} on {self.source.net}"
        ):
            raise ValueError("Supply voltage label candidate must match its source")


def supply_voltage_label_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    scan = SupplyVoltageLabelScan(observed)
    return tuple(
        SupplyVoltageLabelCandidate(
            RULE_ID,
            f"{item.pin}: {item.function} on {item.net}",
            "The native pin function and assigned net have different explicit nominal voltage "
            "labels. Review the approved pinout and supply design. Labels do not establish "
            "actual voltage or device tolerance.",
            project_supply_voltage_label(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings)
    )
