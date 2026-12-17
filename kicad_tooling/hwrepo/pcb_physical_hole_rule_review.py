"""Check authored board-wide physical_hole_clearance coverage in native DRC rules."""

from pathlib import Path

from .design_lint_pcb_physical_hole_evidence import (
    RULE_ID,
    PhysicalHoleClearanceRuleCandidate,
    PhysicalHoleClearanceRuleEvidence,
    project_physical_hole_clearance_rule,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_rule_parser import (
    NativeDrcRuleDeclaration,
    NativeRuleConstraint,
    native_clearance_limit_issue,
    native_constraints,
    native_rule_declarations,
)
from .pcb_drc_source_evidence import source_bound_drc_evidence, verify_source_bound_drc_unchanged
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def physical_hole_clearance_coverage_issue(
    rule_name: str,
    minimum_nm: int,
    constraints: tuple[NativeRuleConstraint, ...],
    ignored_checks: frozenset[str],
    declarations: tuple[NativeDrcRuleDeclaration, ...] = (),
) -> str | None:
    """Require an unambiguous unconditional blocking physical_hole_clearance minimum."""
    if any(item.name == "unresolved_text_variable" for item in constraints):
        return "Native rule text contains an unresolved substitution."
    matches = tuple(
        item
        for item in constraints
        if item.rule_name.casefold() == rule_name.casefold()
        and item.name == "physical_hole_clearance"
    )
    named_ordinals = {
        item.ordinal for item in constraints if item.rule_name.casefold() == rule_name.casefold()
    }
    named_ordinals.update(
        item.ordinal for item in declarations if item.name.casefold() == rule_name.casefold()
    )
    if len(named_ordinals) > 1:
        return "Multiple native rules share the project-named rule identity."
    if len(matches) != 1:
        return "The named rule must contain exactly one physical_hole_clearance constraint."
    rule = matches[0]
    if rule.issue or rule.severity_issue:
        return rule.issue or rule.severity_issue
    if rule.severity != "error" or "hole_clearance" in ignored_checks:
        return "PhysicalHoleClearance must be enabled at error severity."
    if rule.condition or not rule.condition_unconditional or rule.layer is not None:
        return "The authored board-wide physical_hole_clearance requirement needs an unconditional rule."
    if rule.minimum_nm is None or rule.minimum_nm < minimum_nm or rule.maximum_nm is not None:
        return "The native physical_hole_clearance minimum does not cover the authored bound."
    if any(
        item.name == "physical_hole_clearance" and item.ordinal > rule.ordinal
        for item in constraints
    ):
        return "A later physical_hole_clearance constraint may override the named rule."
    limit_issue = native_clearance_limit_issue(max(minimum_nm, rule.minimum_nm))
    if limit_issue is not None:
        return limit_issue
    radius_rules = tuple(
        item
        for item in constraints
        if item.name in {"physical_clearance", "physical_hole_clearance"}
    )
    if any(not item.condition and not item.condition_unconditional for item in radius_rules):
        return "A physical clearance rule has an unsupported or empty condition."
    unconditional = tuple(item for item in radius_rules if item.condition_unconditional)
    if any(item.issue is not None or item.minimum_nm is None for item in unconditional):
        return "The unconditional physical clearance search radius cannot be determined."
    if not unconditional or max(item.minimum_nm or 0 for item in unconditional) < minimum_nm:
        return "The unconditional physical clearance search radius is below the project minimum."
    return None


def physical_hole_clearance_rule_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
) -> tuple[PhysicalHoleClearanceRuleCandidate, ...]:
    """Review the source-bound native physical_hole_clearance configuration."""
    requirement = policy.pcb_physical_hole_clearance_rule_map
    if requirement is None or config.kind is not ProjectKind.PCB:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    if any(item.rule_id == RULE_ID and item.mode == "off" for item in policy.rules):
        return ()
    source = source_bound_drc_evidence(root, config, source_hashes, native_summary)
    issue = physical_hole_clearance_coverage_issue(
        requirement.rule_name,
        requirement.minimum_clearance_nm,
        native_constraints(source.rules_source),
        source.ignored_checks,
        () if "${" in source.rules_source else native_rule_declarations(source.rules_source),
    )
    findings: tuple[PhysicalHoleClearanceRuleCandidate, ...] = ()
    if issue is not None:
        evidence = PhysicalHoleClearanceRuleEvidence(
            source, requirement, config.kicad_version, issue
        )
        findings = (
            PhysicalHoleClearanceRuleCandidate(
                rule_id=RULE_ID,
                subject=f"{requirement.rule_name}: physical_hole_clearance",
                message=f"Reviewed physical_hole_clearance minimum {requirement.minimum_clearance_nm} nm lacks confirmed native coverage. {issue}",
                evidence=project_physical_hole_clearance_rule(evidence).evidence,
                source_evidence=evidence,
            ),
        )
    verify_source_bound_drc_unchanged(root, config, source_hashes, source)
    return findings
