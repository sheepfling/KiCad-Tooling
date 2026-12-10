"""Review source-bound KiCad rules for project-authored courtyard edge limits."""

from __future__ import annotations

from pathlib import Path

from .design_lint_policy_indexes import (
    DesignLintPolicyIndexes,
    policy_indexes_for,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId
from .pcb_drc_rule_parser import (
    NativeRuleConstraint,
    native_clearance_limit_issue,
    native_constraints,
)
from .pcb_drc_source_evidence import (
    source_bound_drc_evidence,
    verify_source_bound_drc_unchanged,
)
from .pcb_mechanical_edge_candidate_evidence import (
    PcbMechanicalEdgeCandidateSource,
    PcbMechanicalEdgeClearanceCandidate,
    PcbMechanicalEdgeNativeConstraint,
)
from .pcb_mechanical_edge_models import PcbMechanicalEdgeClearanceRequirement
from .project_configuration_sources import ProjectConfigurationSources
from .project_models import ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID: DesignLintRuleId = "pcb.mechanical_edge_clearance_rule_coverage"
_EDGE_CONDITION = "B.Layer == 'Edge.Cuts'"


def mechanical_edge_rule_coverage_issue(
    requirement: PcbMechanicalEdgeClearanceRequirement,
    constraints: tuple[NativeRuleConstraint, ...],
    *,
    kicad_version: str | None = None,
) -> str | None:
    if any(item.name == "unresolved_text_variable" for item in constraints):
        return "Native DRC rule text contains a text variable substitution this audit does not evaluate."
    named = tuple(
        item
        for item in constraints
        if item.rule_name.casefold() == requirement.rule_name.casefold()
    )
    if not named:
        return "The named native DRC rule is missing."

    physical = tuple(item for item in named if item.name == "physical_clearance")
    if not physical:
        return "The named native DRC rule has no physical_clearance constraint."
    if len(physical) != 1:
        return "The named native DRC rule has multiple physical_clearance constraints."

    competing = tuple(
        item
        for item in constraints
        if item.name == "physical_clearance"
        and item.layer == requirement.courtyard_layer
        and item.condition == _EDGE_CONDITION
        and item.rule_name.casefold() != requirement.rule_name.casefold()
    )
    if competing:
        names = ", ".join(sorted({item.rule_name for item in competing}))
        return f"Other native rules target the same courtyard-edge scope: {names}."

    item = physical[0]
    if item.issue is not None:
        return item.issue
    if item.severity_issue is not None:
        return item.severity_issue
    if item.severity == "ignore":
        return "The native DRC rule explicitly ignores matching courtyard-edge violations."
    if item.severity in {"warning", "exclusion"}:
        return f"The native DRC rule severity is {item.severity!r}, not a blocking error."
    if item.condition != _EDGE_CONDITION or item.layer != requirement.courtyard_layer:
        return (
            "The native rule does not target the exact board edge and courtyard layer "
            "declared by the project."
        )
    if item.minimum_nm != requirement.minimum_clearance_nm or item.maximum_nm is not None:
        return "The native physical-clearance bound differs from the project minimum."
    limit_issue = native_clearance_limit_issue(requirement.minimum_clearance_nm)
    if limit_issue is not None:
        return limit_issue
    opposite_layer = (
        "B.Courtyard" if requirement.courtyard_layer == "F.Courtyard" else "F.Courtyard"
    )
    later = tuple(
        other
        for other in constraints
        if other.name == "physical_clearance"
        and other.ordinal > item.ordinal
        and not (other.layer == opposite_layer and other.issue is None)
    )
    if later:
        names = ", ".join(f"{other.rule_name} (rule {other.ordinal})" for other in later)
        return f"Later native physical-clearance rules may override this scope: {names}."
    radius_rules = tuple(
        other
        for other in constraints
        if other.name in {"physical_clearance", "physical_hole_clearance"}
    )
    if any(not other.condition and not other.condition_unconditional for other in radius_rules):
        return "A physical-clearance rule has an unsupported or empty condition clause."
    unconditional = tuple(other for other in radius_rules if other.condition_unconditional)
    if any(other.issue is not None or other.minimum_nm is None for other in unconditional):
        return "The unconditional physical-clearance search radius cannot be determined."
    if unconditional:
        radius = max(other.minimum_nm or 0 for other in unconditional)
        if radius < requirement.minimum_clearance_nm:
            return (
                "The unconditional physical-clearance search radius is below the project minimum."
            )
    elif kicad_version != "10.0.5":
        return (
            "Conditional-only physical-clearance coverage is not established for this KiCad "
            "version; require a sufficient unconditional physical-clearance search radius."
        )
    return None


def mechanical_edge_rule_coverage_candidates(
    root: Path,
    project_configuration_sources: ProjectConfigurationSources,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
    *,
    policy_indexes: DesignLintPolicyIndexes | None = None,
) -> tuple[PcbMechanicalEdgeClearanceCandidate, ...]:
    """Emit REVIEW candidates when exact courtyard-to-board-edge DRC rules are absent."""
    config = project_configuration_sources.config
    requirements = policy.pcb_mechanical_edge_clearance_map
    if requirements is None or config.kind is not ProjectKind.PCB:
        return ()
    policy_indexes = policy_indexes_for(policy, policy_indexes)
    mode = policy_indexes.mode_for(RULE_ID, "review")
    if mode == "off":
        return ()

    evidence = source_bound_drc_evidence(
        root,
        project_configuration_sources,
        source_hashes,
        native_summary,
    )
    constraints = native_constraints(evidence.rules_source)
    candidates: list[PcbMechanicalEdgeClearanceCandidate] = []
    for requirement in requirements.requirements:
        issue = mechanical_edge_rule_coverage_issue(
            requirement, constraints, kicad_version=config.kicad_version
        )
        if issue is None:
            continue
        candidates.append(
            PcbMechanicalEdgeClearanceCandidate.from_source_evidence(
                PcbMechanicalEdgeCandidateSource(
                    requirements=requirements,
                    requirement=requirement,
                    constraints=tuple(
                        PcbMechanicalEdgeNativeConstraint.from_native(item) for item in constraints
                    ),
                    bound_drc=evidence,
                    kicad_version=config.kicad_version,
                    coverage_issue=issue,
                )
            )
        )
    verify_source_bound_drc_unchanged(
        root,
        project_configuration_sources,
        source_hashes,
        evidence,
    )
    return tuple(candidates)
