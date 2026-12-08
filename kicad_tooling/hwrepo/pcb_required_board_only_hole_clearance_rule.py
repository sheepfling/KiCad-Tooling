"""Shared exact-rule evaluation for authored board-only NPTH clearances."""

from __future__ import annotations

from .pcb_drc_rule_parser import (
    NativeRuleConstraint,
    native_clearance_limit_issue,
)
from .pcb_required_board_only_reference_models import PcbRequiredBoardOnlyReference


def required_board_only_hole_clearance_disjoint_conditions(
    requirements: tuple[PcbRequiredBoardOnlyReference, ...],
    current_condition: str,
) -> frozenset[str]:
    """Return exact, authored edge/copper scopes proven disjoint from one rule."""
    conditions: set[str] = set()
    for requirement in requirements:
        if requirement.npth_board_edge_clearance_rule_name is not None:
            conditions.add(f"A.Reference == '{requirement.reference}' && B.Layer == 'Edge.Cuts'")
        if requirement.npth_board_copper_clearance_rule_name is not None:
            conditions.add(f"A.Reference == '{requirement.reference}' && B.Layer == '*.Cu'")
    conditions.discard(current_condition)
    return frozenset(conditions)


def required_board_only_hole_clearance_rule_issue(
    rule_name: str | None,
    minimum_nm: int | None,
    constraints: tuple[NativeRuleConstraint, ...],
    *,
    condition: str,
    target: str,
    condition_description: str,
    target_description: str,
    kicad_version: str | None,
    disjoint_requirement_conditions: frozenset[str] = frozenset(),
    ignored_checks: frozenset[str] = frozenset(),
) -> str | None:
    """Return why one authored hole-clearance rule lacks exact native coverage."""
    if rule_name is None or minimum_nm is None:
        return f"The board-only reference has no authored NPTH {target} clearance requirement."
    if "hole_clearance" in ignored_checks:
        return "The native DRC project settings ignore hole_clearance violations."
    limit_issue = native_clearance_limit_issue(minimum_nm)
    if limit_issue is not None:
        return limit_issue

    named = tuple(item for item in constraints if item.rule_name.casefold() == rule_name.casefold())
    if not named:
        return f"The named native NPTH {target} DRC rule is missing."
    if any(item.name == "unresolved_text_variable" for item in named):
        return "The named native DRC rule contains an unevaluated text variable."
    holes = tuple(item for item in named if item.name == "physical_hole_clearance")
    if not holes:
        return "The named native rule has no physical_hole_clearance constraint."
    if len(holes) != 1:
        return "The named native rule has multiple physical_hole_clearance constraints."

    item = holes[0]
    if item.issue is not None:
        return item.issue
    if item.severity_issue is not None:
        return item.severity_issue
    if item.severity == "ignore":
        return f"The native NPTH {target} rule explicitly ignores matching violations."
    if item.severity in {"warning", "exclusion"}:
        return f"The native NPTH {target} rule severity is {item.severity!r}, not a blocking error."
    if item.condition != condition:
        return f"The native rule does not target {condition_description}."
    if item.minimum_nm != minimum_nm or item.maximum_nm is not None:
        return "The native physical_hole_clearance bound differs from the project minimum."
    if kicad_version != "10.0.5":
        return (
            f"Conditional physical_hole_clearance coverage for {target_description} is "
            "validated only on KiCad 10.0.5; the pinned 10.0.0 lane does not apply this "
            "condition to the NPTH fault."
        )

    later = tuple(
        other
        for other in constraints
        if other.name == "physical_hole_clearance"
        and other.ordinal > item.ordinal
        and other.condition not in disjoint_requirement_conditions
    )
    if later:
        names = ", ".join(sorted({other.rule_name for other in later}))
        return f"Later physical_hole_clearance rules may override this scope: {names}."
    return None
