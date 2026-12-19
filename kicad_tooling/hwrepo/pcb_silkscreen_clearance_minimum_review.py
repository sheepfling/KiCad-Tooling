"""Check authored silk clearance against source-bound native DRC rules."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_silkscreen_clearance_evidence import (
    PcbSilkscreenClearanceCandidate,
    PcbSilkscreenClearanceFindingEvidence,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_rule_identity import ambiguous_rule_identity, coverage_rule_declarations
from .pcb_drc_rule_parser import (
    NativeDrcRuleDeclaration,
    NativeRuleConstraint,
    native_constraints,
)
from .pcb_drc_source_evidence import (
    source_bound_drc_evidence,
    verify_source_bound_drc_unchanged,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = "pcb.silkscreen_clearance_minimum_underconfigured"
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def silkscreen_clearance_rule_coverage_issue(
    rule_name: str,
    minimum_nm: int,
    constraints: tuple[NativeRuleConstraint, ...],
    ignored_checks: frozenset[str] = frozenset(),
    declarations: tuple[NativeDrcRuleDeclaration, ...] = (),
) -> str | None:
    """Require one unconditional, blocking silk-clearance rule with the authored floor."""
    if any(item.name == "unresolved_text_variable" for item in constraints):
        return "Native DRC rule text contains a text variable substitution this audit does not evaluate."
    named = tuple(item for item in constraints if item.rule_name.casefold() == rule_name.casefold())
    if ambiguous_rule_identity(rule_name, constraints, declarations):
        return "Multiple native rules share the project-named rule identity."
    if not named:
        return "The project-named native DRC rule is missing."
    silk_rules = tuple(item for item in named if item.name == "silk_clearance")
    if not silk_rules:
        return "The project-named native DRC rule has no silk_clearance constraint."
    if len(silk_rules) != 1:
        return "The project-named native DRC rule has multiple silk_clearance constraints."
    rule = silk_rules[0]
    if rule.issue is not None:
        return rule.issue
    if rule.severity_issue is not None:
        return rule.severity_issue
    if rule.severity == "ignore":
        return "The native DRC rule explicitly ignores matching silkscreen-clearance violations."
    if rule.severity != "error":
        return f"The native DRC rule severity is {rule.severity!r}, not a blocking error."
    if rule.condition or not rule.condition_unconditional:
        return "The project requirement is board-wide but the native rule is conditional."
    if rule.layer is not None:
        return "The project requirement is board-wide but the native rule is layer-restricted."
    if rule.minimum_nm is None or rule.minimum_nm < minimum_nm or rule.maximum_nm is not None:
        return (
            "The native silk_clearance bound differs from or is weaker than the authored minimum."
        )
    later = tuple(
        item
        for item in constraints
        if item.name == "silk_clearance" and item.ordinal > rule.ordinal
    )
    if later:
        names = ", ".join(f"{item.rule_name!r} (rule {item.ordinal})" for item in later)
        return f"Later silk_clearance rule(s) may override the project-named rule: {names}."
    if "silk_over_copper" in ignored_checks:
        return "The native DRC report records silk_over_copper as ignored."
    return None


def silkscreen_clearance_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
) -> tuple[PcbSilkscreenClearanceCandidate, ...]:
    """Review authored board-wide silk clearance against bound custom DRC rules."""
    requirement = policy.pcb_silkscreen_clearance_minimum_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    if any(item.rule_id == RULE_ID and item.mode == "off" for item in policy.effective_rules):
        return ()
    source = source_bound_drc_evidence(root, config, source_hashes, native_summary)
    constraints = native_constraints(source.rules_source)
    issue = silkscreen_clearance_rule_coverage_issue(
        requirement.rule_name,
        requirement.minimum_silkscreen_clearance_nm,
        constraints,
        source.ignored_checks,
        coverage_rule_declarations(source.rules_source),
    )
    candidate: tuple[PcbSilkscreenClearanceCandidate, ...] = ()
    if issue is not None:
        evidence = PcbSilkscreenClearanceFindingEvidence(
            requirement=requirement,
            source=source,
            kicad_version=config.kicad_version,
            coverage_issue=issue,
        )
        candidate = (
            PcbSilkscreenClearanceCandidate.from_source_evidence(
                evidence,
                subject=f"{requirement.rule_name}: board-wide silk_clearance rule",
                message=(
                    f"The project-authored {requirement.minimum_silkscreen_clearance_nm} nm "
                    "silkscreen clearance requirement does not have confirmed, unambiguous, "
                    f"blocking custom DRC coverage: {issue} Review the `.kicad_dru` rule and "
                    "rerun native DRC. A board-level `min_silk_clearance` setting alone does "
                    "not establish the pad-to-soldermask clearance checked here."
                ),
            ),
        )
    verify_source_bound_drc_unchanged(root, config, source_hashes, source)
    return candidate
