"""Source evidence for mapped return domains across connector references."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage import source_matched_connector_return_comparison_groups
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import (
    is_return_function,
    partition_peer_assignments,
    pin_function_is_generic,
)
from .connector_mapped_role_contacts import source_matched_role_contacts
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.mapped_cross_return_domain_split"


@dataclass(frozen=True, slots=True)
class MappedCrossReturnEvidence:
    """Current mapped returns sharing one domain across distinct connectors."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        current = {
            item.component_pin: item
            for item in source_matched_role_contacts(self.observed, self.coverage, "return")
        }
        pins = tuple(item.component_pin for item in self.contacts)
        if pins != tuple(sorted(set(pins))) or len({p.rpartition(".")[0] for p in pins}) < 2:
            raise ValueError("Cross return contacts need distinct ordered connector references")
        if any(current.get(pin) != item for pin, item in zip(pins, self.contacts)):
            raise ValueError("Cross return contacts must match current source evidence")
        if len({item.voltage_domain for item in self.contacts}) != 1:
            raise ValueError("Cross return contacts must share a mapped domain")
        if len({item.nets[0] for item in self.contacts}) < 2:
            raise ValueError("Cross return contacts must span multiple native nets")
        scopes = source_matched_connector_return_comparison_groups(self.observed, self.coverage)
        partitions = partition_peer_assignments(
            {item.component_pin: item.nets for item in self.contacts}, scopes
        )
        if len(partitions) != 1:
            raise ValueError("Cross return contacts must belong to one reviewed comparison scope")
        if not any(
            not pin_function_is_generic(item.symbol_function)
            and not is_return_function(item.symbol_function or "")
            for item in self.contacts
        ):
            raise ValueError("Native return and generic roles use the existing comparison")

    def project(self) -> CandidateEvidenceProjection:
        return CandidateEvidenceProjection(
            rule_id=RULE_ID,
            evidence={
                "component_pin": tuple(item.component_pin for item in self.contacts),
                "reviewed_voltage_domain": (str(self.contacts[0].voltage_domain),),
                "assigned_nets": tuple(sorted({item.nets[0] for item in self.contacts})),
                "role_classification_sources": tuple(
                    f"{item.component_pin}: project role=return; "
                    f"native function={item.symbol_function or '<unnamed>'}"
                    for item in self.contacts
                ),
                "interface_catalog_sha256": (str(self.coverage.interface_catalog_sha256),),
            },
        )


@dataclass(frozen=True, slots=True)
class MappedCrossReturnCandidate(Candidate):
    source_evidence: MappedCrossReturnEvidence

    @classmethod
    def from_source(
        cls, source: MappedCrossReturnEvidence, *, subject: str, message: str
    ) -> MappedCrossReturnCandidate:
        projection = source.project()
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source_evidence.project()
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Cross return candidate must match its source projection")
