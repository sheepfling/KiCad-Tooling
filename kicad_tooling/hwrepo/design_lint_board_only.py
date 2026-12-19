"""Inspect native board rules without requiring a schematic netlist."""

from pathlib import Path
from typing import Literal

from .contracts import read_model
from .design_lint_board_only_evidence import BoardOnlyLintEvidence
from .design_lint_board_only_policy import unsupported_board_only_policy
from .design_lint_catalog import rule_catalog
from .design_lint_finding_disposition import resolve_candidate_dispositions
from .design_lint_ignore_expiry import decision_expired
from .design_lint_pcb_rule_collection import collect_pcb_rule_candidates
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_report_models import DesignLintReport
from .kicad_compatibility import require_cli_profile
from .native_project_validation_models import ValidationSummary
from .pcb_drc_source_evidence import (
    source_bound_drc_evidence,
    verify_source_bound_drc_unchanged,
)
from .project_models import ProjectConfig, ProjectKind
from .project_source_hashes import hash_project_sources


def inspect_board_only(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, native_summary: Path
) -> DesignLintReport:
    """Evaluate supported board-rule checks against a bound native DRC receipt."""
    if config.kind is not ProjectKind.PCB_ONLY:
        raise ValueError("Board-only inspection requires a PCB-only project")
    require_cli_profile(config)
    unsupported = unsupported_board_only_policy(policy)
    if unsupported:
        raise ValueError(f"Board-only inspection cannot evaluate configured maps: {unsupported}")
    source_hashes = hash_project_sources(root, config.source_roots)
    evidence = source_bound_drc_evidence(root, config, source_hashes, native_summary)
    catalog = rule_catalog()
    modes: dict[str, Literal["review", "block", "off"]] = {
        rule.rule_id: rule.default_mode for rule in catalog.rules
    }
    candidates = collect_pcb_rule_candidates(root, config, policy, source_hashes, native_summary)
    disposition = resolve_candidate_dispositions(
        (*candidates[0], *candidates[1]),
        modes,
        {item.rule_id: item for item in policy.effective_rules},
        {item.fingerprint: item for item in policy.ignores},
        policy.review_date,
    )
    if disposition.issue:
        raise ValueError(disposition.issue)
    stale = tuple(item for item in policy.ignores if item.fingerprint not in disposition.seen)
    expired = tuple(item for item in policy.ignores if decision_expired(item, policy.review_date))
    expired_rules = tuple(
        item for item in policy.rules if decision_expired(item, policy.review_date)
    )
    opened = tuple(item for item in disposition.findings if item.disposition == "OPEN")
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"] = (
        "FAIL"
        if any(item.mode == "block" for item in opened)
        else "REVIEW"
        if opened or stale or expired or expired_rules
        else "PASS"
    )
    summary = read_model(evidence.summary_file, ValidationSummary)
    verify_source_bound_drc_unchanged(root, config, source_hashes, evidence)
    return DesignLintReport(
        schema_version="14",
        status=status,
        project_id=config.project_id,
        source_hashes=source_hashes,
        native_summary=str(evidence.summary_file),
        native_status=summary.status,
        board_only_evidence=BoardOnlyLintEvidence(
            project_path=evidence.project_path,
            project_sha256=evidence.project_sha256,
            board_path=evidence.board_path,
            board_sha256=evidence.board_sha256,
            rules_path=evidence.rules_path,
            rules_sha256=evidence.rules_sha256,
            summary_path=evidence.native_summary_path,
            summary_sha256=evidence.native_summary_sha256,
            drc_path=evidence.native_drc_path,
            drc_sha256=evidence.native_drc_sha256,
            command_sha256=evidence.command_sha256,
            kicad_version=config.kicad_version,
            toolchain_image=config.image,
            native_drc_status="PASS" if summary.checks["drc"].status == "PASS" else "FAIL",
        ),
        rule_catalog=catalog,
        findings=disposition.findings,
        stale_ignores=stale,
        policy_ignores=policy.ignores,
        expired_ignores=expired,
        expired_rule_overrides=expired_rules,
        review_date=policy.review_date,
        rule_overrides=policy.rules,
        next_actions=(
            ("Review board-rule findings and unresolved policy decisions.",)
            if status != "PASS"
            else ()
        ),
    )
