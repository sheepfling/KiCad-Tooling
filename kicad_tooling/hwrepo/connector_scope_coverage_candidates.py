"""Review connector pin scopes that leave otherwise comparable peers isolated."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import (
    source_matched_connector_pin_evidence,
    source_matched_connector_return_comparison_groups,
    source_matched_connector_supply_comparison_groups,
)
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import similar_connector_pin_groups
from .design_lint_connector_scope_singleton_candidate_evidence import (
    RULE_ID,
    ConnectorScopeKind,
    ConnectorScopeSingletonCandidate,
    ConnectorScopeSingletonSourceEvidence,
)
from .netlist_contract_models import NetlistContract

__all__ = ("RULE_ID", "connector_scope_singleton_candidates")


def connector_scope_singleton_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[ConnectorScopeSingletonCandidate, ...]:
    """Prompt when a reviewed scope leaves a comparable connector without peers.

    Only source-matched connector pinouts are considered. The rule reports a
    coverage consequence of a scope; it does not ask that pins use the same
    net or imply that the scoped interfaces are electrically related.
    """
    if coverage is None:
        return ()

    pin_evidence = source_matched_connector_pin_evidence(observed, coverage)
    if not pin_evidence:
        return ()

    return_groups = source_matched_connector_return_comparison_groups(observed, coverage)
    supply_groups = source_matched_connector_supply_comparison_groups(observed, coverage)
    candidates: list[ConnectorScopeSingletonCandidate] = []

    for group in similar_connector_pin_groups(
        observed,
        reviewed_connector_pins=pin_evidence,
        include_consistent=True,
    ):
        if group.function == "ground/return":
            scope_kind: ConnectorScopeKind = "return_comparison_group"
            scope_map = return_groups
        elif group.reviewed_role == "supply" and group.reviewed_voltage_domain is not None:
            scope_kind = "supply_comparison_group"
            scope_map = supply_groups
        else:
            # Signal comparison scope remains with its dedicated connector
            # checks. This prompt is limited to mapped power-reference roles.
            continue

        references = tuple(
            sorted(
                {pin.rsplit(".", 1)[0] for pin in group.pins},
                key=lambda reference: (reference.casefold(), reference),
            )
        )
        if len(references) < 2 or any(
            reference.casefold() not in {key.casefold() for key in scope_map}
            for reference in references
        ):
            # Incomplete scopes retain the existing broad comparison.
            continue

        scope_by_reference = {reference.casefold(): scope for reference, scope in scope_map.items()}
        references_by_scope: dict[str, set[str]] = defaultdict(set)
        for reference in references:
            scope = scope_by_reference[reference.casefold()]
            references_by_scope[scope.group.casefold()].add(reference)

        isolated_references = tuple(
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
        if not isolated_references:
            continue

        candidates.append(
            ConnectorScopeSingletonCandidate.from_source_evidence(
                ConnectorScopeSingletonSourceEvidence(
                    observed=observed,
                    coverage=coverage,
                    pin_group=group,
                    scope_kind=scope_kind,
                )
            )
        )

    return tuple(candidates)
