"""Source-bound evidence for connector comparison-scope singleton findings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .connector_comparison_scope_types import (
    ConnectorComparisonScope,
    ConnectorComparisonScopes,
)
from .connector_coverage import (
    source_matched_connector_pin_evidence,
    source_matched_connector_return_comparison_groups,
    source_matched_connector_supply_comparison_groups,
)
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import similar_connector_pin_groups
from .connector_peer_pin_models import SimilarConnectorPinGroup
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.return_supply_scope_singleton"
ScopeKind = Literal["return_comparison_group", "supply_comparison_group"]
REVIEW_MESSAGE = (
    "Current source-matched connector pinouts place these otherwise comparable contacts into "
    "scopes where at least one reference has no peer. The existing peer checks do not compare "
    "that reference with the other mapped connectors. Review whether the narrower scope is "
    "intentional or needs adjustment. Scope membership does not require a shared net or prove "
    "electrical isolation."
)


@dataclass(frozen=True, slots=True)
class ConnectorScopeBinding:
    """One connector's current authored comparison group and review basis."""

    reference: str
    scope: ConnectorComparisonScope


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonCandidateSource:
    """Retain the source netlist, mapped coverage, peer group, and selected scopes."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    group: SimilarConnectorPinGroup
    scope_kind: ScopeKind
    scope_bindings: tuple[ConnectorScopeBinding, ...]

    def __post_init__(self) -> None:
        _, expected_scope_kind = _role_and_scope_kind(self.group)
        if self.scope_kind != expected_scope_kind:
            raise ValueError("Connector scope kind must match the retained peer group")
        if self.coverage.interface_catalog_sha256 is None:
            raise ValueError("Connector scope evidence requires an interface catalog digest")

        references = _references(self.group)
        if (
            len(references) < 2
            or tuple(binding.reference for binding in self.scope_bindings) != references
        ):
            raise ValueError("Connector scope bindings must cover the retained peer group")

        pin_evidence = source_matched_connector_pin_evidence(self.observed, self.coverage)
        if not pin_evidence or self.group not in similar_connector_pin_groups(
            self.observed,
            reviewed_connector_pins=pin_evidence,
            include_consistent=True,
        ):
            raise ValueError("Connector peer group must match current source-bound pin evidence")

        current_scopes = _scopes(self.observed, self.coverage, self.scope_kind)
        current_by_reference = {
            reference.casefold(): scope for reference, scope in current_scopes.items()
        }
        for binding in self.scope_bindings:
            if current_by_reference.get(binding.reference.casefold()) != binding.scope:
                raise ValueError("Connector scope binding must match current source-bound coverage")

    @property
    def role(self) -> str:
        """Return the established subject and evidence role label."""
        return _role_and_scope_kind(self.group)[0]

    @property
    def references(self) -> tuple[str, ...]:
        """Return the deterministic connector identities represented by the peer group."""
        return _references(self.group)

    @property
    def isolated_references(self) -> tuple[str, ...]:
        """Return references that have no other peer in their authored scope."""
        references_by_scope: dict[str, set[str]] = {}
        for binding in self.scope_bindings:
            references_by_scope.setdefault(binding.scope.group.casefold(), set()).add(
                binding.reference
            )
        return tuple(
            sorted(
                (
                    reference
                    for scoped_references in references_by_scope.values()
                    if len(scoped_references) == 1
                    for reference in scoped_references
                ),
                key=lambda reference: (reference.casefold(), reference),
            )
        )


def project_connector_scope_singleton_evidence(
    source: ConnectorScopeSingletonCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the current report contract from retained coverage and pin evidence."""
    scope_by_reference = {
        binding.reference.casefold(): binding.scope for binding in source.scope_bindings
    }
    scope_evidence = tuple(
        sorted(
            (
                f"{reference}: {source.scope_kind}={scope_by_reference[reference.casefold()].group}; "
                f"{scope_by_reference[reference.casefold()].basis}"
                for reference in source.references
            ),
            key=str.casefold,
        )
    )
    pin_assignments = tuple(
        sorted(
            (
                f"{pin}={','.join(nets) if nets else '<unassigned>'}; "
                f"{source.scope_kind}={scope_by_reference[pin.rsplit('.', 1)[0].casefold()].group}"
                for pin, nets in source.group.pins.items()
            ),
            key=str.casefold,
        )
    )
    evidence = {
        "comparison_role": (source.role,),
        "comparable_references": source.references,
        "isolated_references": source.isolated_references,
        "scope_evidence": scope_evidence,
        "mapped_pin_assignments": pin_assignments,
        "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
    }
    if source.coverage.interface_catalog_path is not None:
        evidence["interface_catalog_path"] = (str(source.coverage.interface_catalog_path),)
    evidence.update({pin: nets or ("<unassigned>",) for pin, nets in source.group.pins.items()})
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonCandidate(Candidate):
    """Finding whose report fields are verified against current mapped sources."""

    source_evidence: ConnectorScopeSingletonCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorScopeSingletonCandidateSource,
    ) -> ConnectorScopeSingletonCandidate:
        if not source_evidence.isolated_references:
            raise ValueError("Connector scope candidate requires an isolated comparison scope")
        projection = project_connector_scope_singleton_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.role}: reviewed connector scope leaves a comparable reference "
                "without peers"
            ),
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_scope_singleton_evidence(self.source_evidence)
        expected_subject = (
            f"{self.source_evidence.role}: reviewed connector scope leaves a comparable "
            "reference without peers"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector scope candidate must match its retained source")


def _scopes(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport,
    scope_kind: ScopeKind,
) -> ConnectorComparisonScopes:
    if scope_kind == "return_comparison_group":
        return source_matched_connector_return_comparison_groups(observed, coverage)
    return source_matched_connector_supply_comparison_groups(observed, coverage)


def _references(group: SimilarConnectorPinGroup) -> tuple[str, ...]:
    return tuple(
        sorted(
            {pin.rsplit(".", 1)[0] for pin in group.pins},
            key=lambda reference: (reference.casefold(), reference),
        )
    )


def _role_and_scope_kind(group: SimilarConnectorPinGroup) -> tuple[str, ScopeKind]:
    if group.function == "ground/return":
        return "return", "return_comparison_group"
    if group.reviewed_role == "supply" and group.reviewed_voltage_domain is not None:
        return (
            f"supply in voltage domain {group.reviewed_voltage_domain}",
            "supply_comparison_group",
        )
    raise ValueError("Connector scope candidates require a mapped return or supply peer group")
