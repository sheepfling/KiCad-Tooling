"""Source evidence for mapped supply domains across connector references."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage import source_matched_connector_supply_comparison_groups
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import partition_peer_assignments
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_mapped_supply_comparison import cross_supply_pair_needs_review
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.mapped_cross_supply_domain_split"


@dataclass(frozen=True, slots=True)
class MappedCrossSupplyEvidence:
    """Current mapped supplies sharing one domain across distinct connectors."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        current = {
            item.component_pin: item
            for item in source_matched_role_contacts(self.observed, self.coverage, "supply")
        }
        pins = tuple(item.component_pin for item in self.contacts)
        if pins != tuple(sorted(set(pins))) or len({p.rpartition(".")[0] for p in pins}) < 2:
            raise ValueError("Cross supply contacts need distinct ordered connector references")
        if any(current.get(pin) != item for pin, item in zip(pins, self.contacts)):
            raise ValueError("Cross supply contacts must match current source evidence")
        if len({item.voltage_domain for item in self.contacts}) != 1:
            raise ValueError("Cross supply contacts must share a mapped domain")
        if len({item.nets[0] for item in self.contacts}) < 2:
            raise ValueError("Cross supply contacts must span multiple native nets")
        scopes = source_matched_connector_supply_comparison_groups(self.observed, self.coverage)
        if (
            len(
                partition_peer_assignments(
                    {item.component_pin: item.nets for item in self.contacts}, scopes
                )
            )
            != 1
        ):
            raise ValueError("Cross supply contacts must belong to one reviewed comparison scope")
        if not any(
            cross_supply_pair_needs_review(first, second)
            for index, first in enumerate(self.contacts)
            for second in self.contacts[index + 1 :]
        ):
            raise ValueError("Cross supply evidence requires a distinct native comparison")

    def project(self) -> CandidateEvidenceProjection:
        return CandidateEvidenceProjection(
            rule_id=RULE_ID,
            evidence={
                "component_pin": tuple(item.component_pin for item in self.contacts),
                "reviewed_voltage_domain": (str(self.contacts[0].voltage_domain),),
                "assigned_nets": tuple(sorted({item.nets[0] for item in self.contacts})),
                "role_classification_sources": tuple(
                    f"{item.component_pin}: project role=supply; "
                    f"native function={item.symbol_function or '<unnamed>'}"
                    for item in self.contacts
                ),
                "interface_catalog_sha256": (str(self.coverage.interface_catalog_sha256),),
            },
        )


@dataclass(frozen=True, slots=True)
class MappedCrossSupplyCandidate(Candidate):
    source_evidence: MappedCrossSupplyEvidence

    @classmethod
    def from_source(
        cls, source: MappedCrossSupplyEvidence, *, subject: str, message: str
    ) -> MappedCrossSupplyCandidate:
        projection = source.project()
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source_evidence.project()
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Cross supply candidate must match its source projection")
