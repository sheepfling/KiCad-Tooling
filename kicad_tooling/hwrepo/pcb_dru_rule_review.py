"""Source-bound review candidates for custom PCB DRC rules."""

from __future__ import annotations

import re
from pathlib import Path

from .contracts import repo_path
from .design_lint_pcb_dru_rule_candidate_evidence import (
    PcbDruConflictingSeveritiesCandidate,
    PcbDruConflictingSeveritiesFindingEvidence,
    PcbDruInputRole,
    PcbDruRuleCandidate,
    PcbDruRuleFindingEvidence,
    PcbDruRuleSeverity,
    PcbDruRuleWithoutConstraintCandidate,
    PcbDruRuleWithoutConstraintFindingEvidence,
    PcbDruTextVariableCandidate,
    PcbDruTextVariableFindingEvidence,
    SourceBoundPcbDruInput,
    SourceBoundPcbDruRuleFile,
    is_supported_pcb_dru_kicad_version,
)
from .design_lint_pcb_dru_rule_name_evidence import (
    PcbDruCasefoldRuleNameCandidate,
    PcbDruCasefoldRuleNameFindingEvidence,
    PcbDruDuplicateRuleNameCandidate,
    PcbDruDuplicateRuleNameFindingEvidence,
)
from .evidence import digest
from .pcb_drc_rule_parser import (
    NativeDrcRuleDeclaration,
    NativeDrcRuleWithSeverity,
    NativeIgnoredDrcRule,
    native_ignored_rules_from_declarations,
    native_rule_declarations,
    native_rules_with_conflicting_severities_from_declarations,
    native_rules_with_severity_from_declarations,
)
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

_TEXT_VARIABLE = re.compile(r"\$\{([^{}]+)\}")


def _source_bound_rule_file(
    root: Path | None,
    config: ProjectConfig | None,
    source_hashes: SourceHashInventory | None,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> SourceBoundPcbDruRuleFile | None:
    if source_scan is not None:
        if source_scan.state in {"OUT_OF_SCOPE_PROJECT_KIND", "ABSENT"}:
            return None
        if source_scan.state in {
            "MISSING_FROM_SOURCE_INVENTORY",
            "SOURCE_CHANGED",
            "INVALID_PATH",
            "MALFORMED",
        }:
            raise ValueError(source_scan.detail or "Custom DRC source capture failed")
        if config is not None and (
            source_scan.project_path != config.project
            or source_scan.project_kind != config.kind
            or source_scan.kicad_version != config.kicad_version
        ):
            raise ValueError("Custom DRC source scan belongs to a different project context")
        if source_scan.rule_source_sha256 is None:
            raise ValueError("Captured custom DRC source has no source digest")
        return SourceBoundPcbDruRuleFile(
            source_path=source_scan.rule_source_path,
            source_sha256=source_scan.rule_source_sha256,
            project_kind=source_scan.project_kind,
            kicad_version=source_scan.kicad_version,
        )
    if root is None or config is None or source_hashes is None:
        raise ValueError("Live custom DRC inspection requires project source inputs")
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return None
    root = root.resolve()
    project_file = repo_path(root, config.project)
    relative = project_file.with_suffix(".kicad_dru").relative_to(root).as_posix()
    rules_file = repo_path(root, relative)
    expected_hash = source_hashes.get(relative)
    if not rules_file.exists():
        if expected_hash is not None:
            raise ValueError("Source-bound custom DRC rules disappeared during inspection")
        return None
    if not rules_file.is_file():
        raise ValueError("Custom DRC rules path is not a regular file")
    if expected_hash is None:
        raise ValueError("Custom DRC rules are outside source-bound project inputs")
    if digest(rules_file) != expected_hash:
        raise ValueError("Custom DRC rules differ from source-bound project inputs")
    return SourceBoundPcbDruRuleFile(
        source_path=relative,
        source_sha256=expected_hash,
        project_kind=config.kind,
        kicad_version=config.kicad_version,
    )


def _source_declarations(
    root: Path | None,
    source_file: SourceBoundPcbDruRuleFile,
    source_scan: PcbDruRuleReportSourceScan | None,
) -> tuple[NativeDrcRuleDeclaration, ...]:
    if source_scan is not None:
        return source_scan.rule_declarations
    if root is None:
        raise ValueError("Live custom DRC inspection requires a repository root")
    rules_file = repo_path(root.resolve(), source_file.source_path)
    source = rules_file.read_text(encoding="utf-8")
    if digest(rules_file) != source_file.source_sha256:
        raise ValueError("Custom DRC rules changed during design-lint inspection")
    return native_rule_declarations(source)


def _source_text_facts(
    root: Path | None,
    source_file: SourceBoundPcbDruRuleFile,
    source_scan: PcbDruRuleReportSourceScan | None,
) -> tuple[bool, tuple[str, ...]]:
    if source_scan is not None:
        return source_scan.text_variable_marker_present, source_scan.variable_names
    if root is None:
        raise ValueError("Live custom DRC inspection requires a repository root")
    rules_file = repo_path(root.resolve(), source_file.source_path)
    source = rules_file.read_text(encoding="utf-8")
    if digest(rules_file) != source_file.source_sha256:
        raise ValueError("Custom DRC rules changed during design-lint inspection")
    return "${" in source, tuple(sorted(set(_TEXT_VARIABLE.findall(source))))


def _source_bound_project_input(
    root: Path,
    relative: str,
    role: PcbDruInputRole,
    source_hashes: SourceHashInventory,
) -> SourceBoundPcbDruInput:
    source_file = repo_path(root, relative)
    expected_hash = source_hashes.get(relative)
    if expected_hash is None:
        raise ValueError(f"KiCad {role} source is outside source-bound project inputs")
    if not source_file.is_file():
        raise ValueError(f"Source-bound KiCad {role} source disappeared during inspection")
    if digest(source_file) != expected_hash:
        raise ValueError(f"KiCad {role} source differs from source-bound project inputs")
    return SourceBoundPcbDruInput(
        source_path=relative,
        source_sha256=expected_hash,
        role=role,
    )


def _rule_candidate(
    source_file: SourceBoundPcbDruRuleFile,
    rule: NativeIgnoredDrcRule | NativeDrcRuleWithSeverity,
    severity: PcbDruRuleSeverity,
    *,
    message: str,
) -> PcbDruRuleCandidate:
    source_evidence = PcbDruRuleFindingEvidence(
        source_file=source_file,
        rule=rule,
        severity=severity,
    )
    return PcbDruRuleCandidate.from_source_evidence(
        source_evidence,
        subject=f"{source_file.source_path}#rule[{rule.ordinal}] {rule.name}",
        message=message,
    )


def ignored_custom_drc_rule_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruRuleCandidate, ...]:
    """Prompt for review of each source-bound rule declaring `(severity ignore)`.

    An explicit Ignore may be intentional. Findings therefore describe the
    authored declaration and ask for review without asserting it is a defect.
    """
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    declarations = _source_declarations(root, source_file, source_scan)
    parsed_rules = native_ignored_rules_from_declarations(declarations)
    return tuple(
        _rule_candidate(
            source_file,
            rule,
            "ignore",
            message=(
                f"Custom DRC rule {rule.name!r} explicitly declares `(severity ignore)`; "
                "confirm that suppressing this rule is intentional."
            ),
        )
        for rule in parsed_rules
    )


def excluded_custom_drc_rule_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruRuleCandidate, ...]:
    """Prompt for review of each source-bound rule declaring `(severity exclusion)`."""
    if source_scan is None and config is not None:
        if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
            return ()
        if not is_supported_pcb_dru_kicad_version(config.kicad_version):
            return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    declarations = _source_declarations(root, source_file, source_scan)
    excluded_rules = native_rules_with_severity_from_declarations(declarations, "exclusion")
    return tuple(
        _rule_candidate(
            source_file,
            rule,
            "exclusion",
            message=(
                f"Custom DRC rule {rule.name!r} explicitly declares `(severity exclusion)`; "
                "confirm that excluding its matching violations is intentional."
            ),
        )
        for rule in excluded_rules
    )


def text_variable_custom_drc_rule_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruTextVariableCandidate, ...]:
    """Request review when source contains a KiCad substitution not evaluated here."""
    if (
        source_scan is None
        and config is not None
        and not is_supported_pcb_dru_kicad_version(config.kicad_version)
    ):
        return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    has_text_variable_marker, variable_names = _source_text_facts(root, source_file, source_scan)
    if not has_text_variable_marker:
        return ()
    if source_scan is not None:
        project_source = source_scan.project_source
        board_source = source_scan.board_source
        if project_source is None or board_source is None:
            raise ValueError("Custom DRC text-variable scan is missing paired source identities")
    else:
        if root is None or config is None or source_hashes is None:
            raise ValueError("Live text-variable inspection requires project source inputs")
        root = root.resolve()
        project_relative = str(config.project)
        board_relative = Path(project_relative).with_suffix(".kicad_pcb").as_posix()
        project_source = _source_bound_project_input(
            root, project_relative, "project", source_hashes
        )
        board_source = _source_bound_project_input(root, board_relative, "board", source_hashes)
    source_evidence = PcbDruTextVariableFindingEvidence(
        source_file=source_file,
        project_source=project_source,
        board_source=board_source,
        variable_names=variable_names,
    )
    return (
        PcbDruTextVariableCandidate.from_source_evidence(
            source_evidence,
            subject=f"{source_file.source_path}#text-variable-substitution",
            message=(
                "This custom DRC source contains text-variable substitution that this audit "
                "does not evaluate. Review the resolved rules and their severity, conditions, "
                "and limits against the project's intended policy."
            ),
        ),
    )


def _rule_without_constraint_candidate(
    source_file: SourceBoundPcbDruRuleFile,
    rule: NativeDrcRuleDeclaration,
) -> PcbDruRuleWithoutConstraintCandidate:
    source_evidence = PcbDruRuleWithoutConstraintFindingEvidence(
        source_file=source_file,
        rule=rule,
    )
    return PcbDruRuleWithoutConstraintCandidate.from_source_evidence(
        source_evidence,
        subject=f"{source_file.source_path}#rule[{rule.ordinal}] {rule.name}",
        message=(
            f"Custom DRC rule {rule.name!r} has no direct constraint clauses. "
            "It may be an inert declaration; confirm this is intentional or add a "
            "specific constraint."
        ),
    )


def custom_drc_rule_without_constraint_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruRuleWithoutConstraintCandidate, ...]:
    """Review source-bound named custom rules that declare no constraints."""
    if (
        source_scan is None
        and config is not None
        and not is_supported_pcb_dru_kicad_version(config.kicad_version)
    ):
        return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    has_text_variable_marker, _ = _source_text_facts(root, source_file, source_scan)
    if has_text_variable_marker:
        return ()
    rules = _source_declarations(root, source_file, source_scan)
    return tuple(
        _rule_without_constraint_candidate(source_file, rule)
        for rule in rules
        if rule.constraint_count == 0
    )


def custom_drc_duplicate_rule_name_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruDuplicateRuleNameCandidate, ...]:
    """Review exact duplicate names in source-bound KiCad 10 custom rules."""
    if (
        source_scan is None
        and config is not None
        and not is_supported_pcb_dru_kicad_version(config.kicad_version)
    ):
        return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    has_text_variable_marker, _ = _source_text_facts(root, source_file, source_scan)
    if has_text_variable_marker:
        return ()

    name_ordinals: dict[str, list[int]] = {}
    for rule in _source_declarations(root, source_file, source_scan):
        name_ordinals.setdefault(rule.name, []).append(rule.ordinal)

    candidates: list[PcbDruDuplicateRuleNameCandidate] = []
    for name, ordinals in name_ordinals.items():
        if len(ordinals) < 2:
            continue
        source_evidence = PcbDruDuplicateRuleNameFindingEvidence(
            source_file=source_file,
            rule_name=name,
            rule_ordinals=tuple(ordinals),
        )
        ordinal_text = ",".join(str(ordinal) for ordinal in ordinals)
        candidates.append(
            PcbDruDuplicateRuleNameCandidate.from_source_evidence(
                source_evidence,
                subject=f"{source_file.source_path}#rules[{ordinal_text}] {name}",
                message=(
                    f"Custom DRC rule name {name!r} appears in declarations {ordinal_text}. "
                    "KiCad treats a rule name as its unique identifier in DRC reports; give each "
                    "rule a distinct name or confirm this duplicate is intentional."
                ),
            )
        )
    return tuple(candidates)


def custom_drc_casefold_rule_name_collision_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruCasefoldRuleNameCandidate, ...]:
    """Prompt when distinct custom DRC names share the same case-folded spelling."""
    if (
        source_scan is None
        and config is not None
        and not is_supported_pcb_dru_kicad_version(config.kicad_version)
    ):
        return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    has_text_variable_marker, _ = _source_text_facts(root, source_file, source_scan)
    if has_text_variable_marker:
        return ()

    groups: dict[str, list[NativeDrcRuleDeclaration]] = {}
    for rule in _source_declarations(root, source_file, source_scan):
        if rule.name:
            groups.setdefault(rule.name.casefold(), []).append(rule)

    candidates: list[PcbDruCasefoldRuleNameCandidate] = []
    ordered_groups = sorted(groups.items(), key=lambda item: item[1][0].ordinal)
    for casefold_key, rules in ordered_groups:
        if len({rule.name for rule in rules}) < 2:
            continue
        rule_names = tuple(rule.name for rule in rules)
        rule_ordinals = tuple(rule.ordinal for rule in rules)
        source_evidence = PcbDruCasefoldRuleNameFindingEvidence(
            source_file=source_file,
            casefold_key=casefold_key,
            rule_names=rule_names,
            rule_ordinals=rule_ordinals,
        )
        ordinal_text = ",".join(str(ordinal) for ordinal in rule_ordinals)
        names_text = ", ".join(repr(name) for name in rule_names)
        candidates.append(
            PcbDruCasefoldRuleNameCandidate.from_source_evidence(
                source_evidence,
                subject=f"{source_file.source_path}#casefold-rules[{ordinal_text}] {casefold_key}",
                message=(
                    f"Custom DRC rule names {names_text} share the case-folded spelling "
                    f"{casefold_key!r}. Confirm that the naming distinction is intentional; "
                    "this prompt does not assert that KiCad treats the rules as duplicates."
                ),
            )
        )
    return tuple(candidates)


def custom_drc_conflicting_severity_candidates(
    root: Path | None = None,
    config: ProjectConfig | None = None,
    source_hashes: SourceHashInventory | None = None,
    *,
    source_scan: PcbDruRuleReportSourceScan | None = None,
) -> tuple[PcbDruConflictingSeveritiesCandidate, ...]:
    """Review source-bound named rules with conflicting direct severities."""
    if (
        source_scan is None
        and config is not None
        and not is_supported_pcb_dru_kicad_version(config.kicad_version)
    ):
        return ()
    source_file = _source_bound_rule_file(root, config, source_hashes, source_scan)
    if source_file is None:
        return ()
    if not is_supported_pcb_dru_kicad_version(source_file.kicad_version):
        return ()
    has_text_variable_marker, _ = _source_text_facts(root, source_file, source_scan)
    if has_text_variable_marker:
        return ()

    candidates: list[PcbDruConflictingSeveritiesCandidate] = []
    for rule in native_rules_with_conflicting_severities_from_declarations(
        _source_declarations(root, source_file, source_scan)
    ):
        source_evidence = PcbDruConflictingSeveritiesFindingEvidence(
            source_file=source_file,
            rule=rule,
        )
        severity_text = ", ".join(rule.severities)
        candidates.append(
            PcbDruConflictingSeveritiesCandidate.from_source_evidence(
                source_evidence,
                subject=f"{source_file.source_path}#rule[{rule.ordinal}] {rule.name}",
                message=(
                    f"Custom DRC rule {rule.name!r} declares conflicting severities in order "
                    f"{severity_text}. Confirm the intended severity for this KiCad version."
                ),
            )
        )
    return tuple(candidates)
