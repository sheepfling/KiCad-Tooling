"""Source-bound evidence for singleton reviewed connector comparison scopes."""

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
ConnectorScopeKind = Literal["return_comparison_group", "supply_comparison_group"]


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonAssignment:
    """One comparable connector and its current authored scope and review basis."""

    reference: str
    scope: ConnectorComparisonScope


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonSourceEvidence:
    """A candidate bound to current native pins and their reviewed connector scopes."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    pin_group: SimilarConnectorPinGroup
    scope_kind: ConnectorScopeKind

    def __post_init__(self) -> None:
        self.validate_current_source()

    @property
    def comparable_references(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {pin.rsplit(".", 1)[0] for pin in self.pin_group.pins},
                key=lambda reference: (reference.casefold(), reference),
            )
        )

    def _scope_map(self) -> ConnectorComparisonScopes:
        if self.scope_kind == "return_comparison_group":
            return source_matched_connector_return_comparison_groups(self.observed, self.coverage)
        return source_matched_connector_supply_comparison_groups(self.observed, self.coverage)

    def _scope_assignments(
        self,
        scopes: ConnectorComparisonScopes,
    ) -> tuple[ConnectorScopeSingletonAssignment, ...]:
        scopes_by_reference = {reference.casefold(): scope for reference, scope in scopes.items()}
        return tuple(
            ConnectorScopeSingletonAssignment(
                reference=reference,
                scope=scopes_by_reference[reference.casefold()],
            )
            for reference in self.comparable_references
            if reference.casefold() in scopes_by_reference
        )

    @property
    def scope_assignments(self) -> tuple[ConnectorScopeSingletonAssignment, ...]:
        self.validate_current_source()
        return self._scope_assignments(self._scope_map())

    @property
    def isolated_references(self) -> tuple[str, ...]:
        assignments = self.scope_assignments
        references_by_scope: dict[str, set[str]] = {}
        for assignment in assignments:
            references_by_scope.setdefault(assignment.scope.group.casefold(), set()).add(
                assignment.reference
            )
        return tuple(
            sorted(
                (
                    reference
                    for references in references_by_scope.values()
                    if len(references) == 1
                    for reference in references
                ),
                key=lambda reference: (reference.casefold(), reference),
            )
        )

    @property
    def comparison_role(self) -> str:
        if self.scope_kind == "return_comparison_group":
            return "return"
        assert self.pin_group.reviewed_voltage_domain is not None
        return f"supply in voltage domain {self.pin_group.reviewed_voltage_domain}"

    @property
    def subject(self) -> str:
        self.validate_current_source()
        return (
            f"{self.comparison_role}: reviewed connector scope leaves a comparable "
            "reference without peers"
        )

    def validate_current_source(self) -> None:
        """Rebuild the mapped comparison group and ensure its scopes remain current."""
        if self.coverage.interface_catalog_sha256 is None:
            raise ValueError("Connector scope evidence requires a reviewed interface catalog")

        pin_evidence = source_matched_connector_pin_evidence(self.observed, self.coverage)
        current_groups = similar_connector_pin_groups(
            self.observed,
            reviewed_connector_pins=pin_evidence,
            include_consistent=True,
        )
        if self.pin_group not in current_groups:
            raise ValueError("Connector scope candidate must match a current source-matched group")

        if self.scope_kind == "return_comparison_group":
            role_matches = self.pin_group.function == "ground/return"
        else:
            role_matches = (
                self.pin_group.reviewed_role == "supply"
                and self.pin_group.reviewed_voltage_domain is not None
            )
        if not role_matches:
            raise ValueError(
                "Connector scope evidence must retain its mapped return or supply role"
            )

        references = self.comparable_references
        scopes = self._scope_map()
        scopes_by_reference = {reference.casefold(): scope for reference, scope in scopes.items()}
        if len(references) < 2 or any(
            reference.casefold() not in scopes_by_reference for reference in references
        ):
            raise ValueError("Connector scope evidence requires complete current peer scopes")

        assignments = self._scope_assignments(scopes)
        references_by_scope: dict[str, set[str]] = {}
        for assignment in assignments:
            references_by_scope.setdefault(assignment.scope.group.casefold(), set()).add(
                assignment.reference
            )
        isolated = tuple(
            reference
            for scoped_references in references_by_scope.values()
            if len(scoped_references) == 1
            for reference in scoped_references
        )
        if not isolated:
            raise ValueError("Connector scope candidate requires a singleton authored comparison")


def project_connector_scope_singleton_evidence(
    source: ConnectorScopeSingletonSourceEvidence,
) -> CandidateEvidenceProjection:
    """Project the established connector scope report fields from current evidence."""
    source.validate_current_source()
    assignments = source.scope_assignments
    assignment_by_reference = {
        assignment.reference.casefold(): assignment for assignment in assignments
    }
    scope_kind = source.scope_kind
    pin_assignments = tuple(
        sorted(
            (
                f"{pin}={','.join(nets) if nets else '<unassigned>'}; "
                f"{scope_kind}={assignment_by_reference[pin.rsplit('.', 1)[0].casefold()].scope.group}"
                for pin, nets in source.pin_group.pins.items()
            ),
            key=str.casefold,
        )
    )
    scope_evidence = tuple(
        sorted(
            (
                f"{assignment.reference}: {scope_kind}={assignment.scope.group}; "
                f"{assignment.scope.basis}"
                for assignment in assignments
            ),
            key=str.casefold,
        )
    )
    catalog_digest = source.coverage.interface_catalog_sha256
    assert catalog_digest is not None
    evidence: dict[str, tuple[str, ...]] = {
        "comparison_role": (source.comparison_role,),
        "comparable_references": source.comparable_references,
        "isolated_references": source.isolated_references,
        "scope_evidence": scope_evidence,
        "mapped_pin_assignments": pin_assignments,
        "interface_catalog_sha256": (str(catalog_digest),),
    }
    if source.coverage.interface_catalog_path is not None:
        evidence["interface_catalog_path"] = (str(source.coverage.interface_catalog_path),)
    evidence.update({pin: nets or ("<unassigned>",) for pin, nets in source.pin_group.pins.items()})
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonCandidate(Candidate):
    """Scope finding whose report projection remains bound to the native source."""

    source_evidence: ConnectorScopeSingletonSourceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorScopeSingletonSourceEvidence,
    ) -> ConnectorScopeSingletonCandidate:
        projection = project_connector_scope_singleton_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=(
                "Current source-matched connector pinouts place these otherwise comparable "
                "contacts into scopes where at least one reference has no peer. The existing "
                "peer checks do not compare that reference with the other mapped connectors. "
                "Review whether the narrower scope is intentional or needs adjustment. Scope "
                "membership does not require a shared net or prove electrical isolation."
            ),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_scope_singleton_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector scope candidate must match its typed source projection")
