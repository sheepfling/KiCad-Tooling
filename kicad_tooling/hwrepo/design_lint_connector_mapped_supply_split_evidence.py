"""Source-bound evidence for split mapped supply contacts."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .connector_mapped_role_contacts import source_matched_role_contacts
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

MAPPED_SUPPLY_SPLIT_RULE_ID: DesignLintRuleId = "connector.mapped_supply_contacts_split_nets"


def source_matched_supply_contacts(
    observed: NetlistContract, coverage: ConnectorCoverageReport
) -> tuple[ConnectorMappedPinEvidence, ...]:
    """Return fitted, assigned supply contacts with current mapped domain evidence."""
    return source_matched_role_contacts(observed, coverage, "supply")


@dataclass(frozen=True, slots=True)
class MappedSupplySplitEvidence:
    """One connector and voltage domain with source-matched split assignments."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        by_pin = {
            item.component_pin: item
            for item in source_matched_supply_contacts(self.observed, self.coverage)
        }
        pins = tuple(item.component_pin for item in self.contacts)
        if len(pins) < 2 or pins != tuple(sorted(set(pins))):
            raise ValueError("Supply split contacts must be distinct and ordered")
        if any(by_pin.get(pin) != item for pin, item in zip(pins, self.contacts)):
            raise ValueError("Supply split contacts must match current source evidence")
        if len({pin.rpartition(".")[0] for pin in pins}) != 1:
            raise ValueError("Supply split contacts must belong to one connector")
        if len({item.voltage_domain for item in self.contacts}) != 1:
            raise ValueError("Supply split contacts must share a mapped domain")
        if all(pin_function_is_generic(item.symbol_function) for item in self.contacts):
            raise ValueError("Generic supply contacts use the existing role comparison")
        if len({item.nets[0] for item in self.contacts}) < 2:
            raise ValueError("Supply split contacts must span multiple native nets")


def project_mapped_supply_split(source: MappedSupplySplitEvidence) -> CandidateEvidenceProjection:
    """Project the validated source records into stable finding fields."""
    return CandidateEvidenceProjection(
        rule_id=MAPPED_SUPPLY_SPLIT_RULE_ID,
        evidence={
            "component_reference": (source.contacts[0].component_pin.rpartition(".")[0],),
            "component_pin": tuple(item.component_pin for item in source.contacts),
            "reviewed_voltage_domain": (str(source.contacts[0].voltage_domain),),
            "assigned_nets": tuple(sorted({item.nets[0] for item in source.contacts})),
            "role_classification_sources": tuple(
                f"{item.component_pin}: project role=supply; native function={item.symbol_function or '<unnamed>'}"
                for item in source.contacts
            ),
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedSupplySplitCandidate(Candidate):
    """Candidate whose report fields retain their typed source projection."""

    source_evidence: MappedSupplySplitEvidence

    @classmethod
    def from_source(
        cls, source: MappedSupplySplitEvidence, *, subject: str, message: str
    ) -> MappedSupplySplitCandidate:
        projection = project_mapped_supply_split(source)
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mapped_supply_split(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Supply split fields must match their source projection")
