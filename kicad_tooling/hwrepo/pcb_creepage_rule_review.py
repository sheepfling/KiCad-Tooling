"""Check authored board-wide creepage coverage in native DRC rules."""

from pathlib import Path

from .design_lint_pcb_creepage_evidence import (
    RULE_ID,
    CreepageRuleCandidate,
    CreepageRuleEvidence,
    project_creepage_rule,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_rule_parser import (
    NativeDrcRuleDeclaration,
    NativeRuleConstraint,
    native_constraints,
    native_rule_declarations,
)
from .pcb_drc_source_evidence import source_bound_drc_evidence, verify_source_bound_drc_unchanged
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def creepage_coverage_issue(
    rule_name: str,
    minimum_nm: int,
    constraints: tuple[NativeRuleConstraint, ...],
    ignored_checks: frozenset[str],
    declarations: tuple[NativeDrcRuleDeclaration, ...] = (),
) -> str | None:
    """Require an unambiguous unconditional blocking creepage minimum."""
    if any(item.name == "unresolved_text_variable" for item in constraints):
        return "Native rule text contains an unresolved substitution."
    matches = tuple(
        item
        for item in constraints
        if item.rule_name.casefold() == rule_name.casefold() and item.name == "creepage"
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
        return "The named rule must contain exactly one creepage constraint."
    rule = matches[0]
    if rule.issue or rule.severity_issue:
        return rule.issue or rule.severity_issue
    if rule.severity != "error" or "creepage" in ignored_checks:
        return "Creepage must be enabled at error severity."
    if rule.condition or not rule.condition_unconditional or rule.layer is not None:
        return "The authored board-wide creepage requirement needs an unconditional rule."
    if rule.minimum_nm is None or rule.minimum_nm < minimum_nm or rule.maximum_nm is not None:
        return "The native creepage minimum does not cover the authored bound."
    if any(item.name == "creepage" and item.ordinal > rule.ordinal for item in constraints):
        return "A later creepage constraint may override the named rule."
    return None


def creepage_rule_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
) -> tuple[CreepageRuleCandidate, ...]:
    """Review the source-bound native creepage configuration."""
    requirement = policy.pcb_creepage_rule_map
    if requirement is None or config.kind is not ProjectKind.PCB:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    if any(item.rule_id == RULE_ID and item.mode == "off" for item in policy.rules):
        return ()
    source = source_bound_drc_evidence(root, config, source_hashes, native_summary)
    issue = creepage_coverage_issue(
        requirement.rule_name,
        requirement.minimum_creepage_nm,
        native_constraints(source.rules_source),
        source.ignored_checks,
        () if "${" in source.rules_source else native_rule_declarations(source.rules_source),
    )
    findings: tuple[CreepageRuleCandidate, ...] = ()
    if issue is not None:
        evidence = CreepageRuleEvidence(source, requirement, config.kicad_version, issue)
        findings = (
            CreepageRuleCandidate(
                rule_id=RULE_ID,
                subject=f"{requirement.rule_name}: creepage",
                message=f"Reviewed creepage minimum {requirement.minimum_creepage_nm} nm lacks confirmed native coverage. {issue}",
                evidence=project_creepage_rule(evidence).evidence,
                source_evidence=evidence,
            ),
        )
    verify_source_bound_drc_unchanged(root, config, source_hashes, source)
    return findings
