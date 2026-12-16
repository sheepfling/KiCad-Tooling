"""Typed evidence for split contacts in one mapped connector role and domain."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_peer_pin_models import ConnectorPinRole
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RETURN_SPLIT_RULE_ID: DesignLintRuleId = "connector.mapped_return_contacts_split_nets"


@dataclass(frozen=True, slots=True)
class MappedRoleSplitEvidence:
    """A single connector's source-matched contacts on distinct native nets."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    role: ConnectorPinRole
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        current = {
            item.component_pin: item
            for item in source_matched_role_contacts(self.observed, self.coverage, self.role)
        }
        pins = tuple(item.component_pin for item in self.contacts)
        if len(pins) < 2 or pins != tuple(sorted(set(pins))):
            raise ValueError("Split contacts must be distinct and ordered")
        if any(current.get(pin) != item for pin, item in zip(pins, self.contacts)):
            raise ValueError("Split contacts must match current source evidence")
        if len({pin.rpartition(".")[0] for pin in pins}) != 1:
            raise ValueError("Split contacts must belong to one connector")
        if len({item.voltage_domain for item in self.contacts}) != 1:
            raise ValueError("Split contacts must share a mapped domain")
        if all(pin_function_is_generic(item.symbol_function) for item in self.contacts):
            raise ValueError("Generic contacts use the existing role comparison")
        if len({item.nets[0] for item in self.contacts}) < 2:
            raise ValueError("Split contacts must span multiple native nets")

    def project(self, rule_id: DesignLintRuleId) -> CandidateEvidenceProjection:
        """Project the validated records into stable report fields."""
        return CandidateEvidenceProjection(
            rule_id=rule_id,
            evidence={
                "component_reference": (self.contacts[0].component_pin.rpartition(".")[0],),
                "component_pin": tuple(item.component_pin for item in self.contacts),
                "reviewed_voltage_domain": (str(self.contacts[0].voltage_domain),),
                "assigned_nets": tuple(sorted({item.nets[0] for item in self.contacts})),
                "role_classification_sources": tuple(
                    f"{item.component_pin}: project role={self.role}; "
                    f"native function={item.symbol_function or '<unnamed>'}"
                    for item in self.contacts
                ),
                "interface_catalog_sha256": (str(self.coverage.interface_catalog_sha256),),
            },
        )


@dataclass(frozen=True, slots=True)
class MappedReturnSplitCandidate(Candidate):
    """A return split candidate bound to the exact projected source records."""

    source_evidence: MappedRoleSplitEvidence

    @classmethod
    def from_source(
        cls, source: MappedRoleSplitEvidence, *, subject: str, message: str
    ) -> MappedReturnSplitCandidate:
        if source.role != "return":
            raise ValueError("Return candidate requires return role evidence")
        projection = source.project(RETURN_SPLIT_RULE_ID)
        return cls(projection.rule_id, subject, message, projection.evidence, source)

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source_evidence.project(RETURN_SPLIT_RULE_ID)
        if (
            self.source_evidence.role != "return"
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
        ):
            raise ValueError("Return candidate fields must match source projection")
