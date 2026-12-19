"""Bind mapped connector voltage-label comparisons to current source evidence."""

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_voltage_labels import (
    MappedVoltageLabelMismatch,
    mapped_voltage_label_mismatches,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "connector.mapped_supply_voltage_label_mismatch"


def project_mapped_voltage_label(
    source: MappedVoltageLabelMismatch, coverage: ConnectorCoverageReport
) -> CandidateEvidenceProjection:
    contact = source.contact
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "component_pin": (contact.component_pin,),
            "interface_signal": (contact.interface_signal,),
            "reviewed_voltage_domain": (str(contact.voltage_domain),),
            "assigned_net": contact.nets,
            "domain_label_volts": (str(source.domain_voltage),),
            "net_label_volts": (str(source.net_voltage),),
            "interface_catalog_sha256": (str(coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedVoltageLabelCandidate(Candidate):
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    source: MappedVoltageLabelMismatch

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        object.__setattr__(self, "observed", snapshot_netlist(self.observed))
        object.__setattr__(self, "coverage", self.coverage.model_copy(deep=True))
        projection = project_mapped_voltage_label(self.source, self.coverage)
        if (
            self.source not in mapped_voltage_label_mismatches(self.observed, self.coverage)
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"{self.source.contact.component_pin}: mapped voltage label mismatch"
        ):
            raise ValueError("Mapped voltage label candidate must match current source")


def mapped_voltage_label_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[Candidate, ...]:
    if coverage is None:
        return ()
    return tuple(
        MappedVoltageLabelCandidate(
            RULE_ID,
            f"{source.contact.component_pin}: mapped voltage label mismatch",
            "The reviewed supply domain and native net label encode different nominal voltages. "
            "Review the interface map and rail assignment. Labels do not establish actual voltage.",
            project_mapped_voltage_label(source, coverage).evidence,
            observed,
            coverage,
            source,
        )
        for source in mapped_voltage_label_mismatches(observed, coverage)
    )
