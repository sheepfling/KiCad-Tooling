"""Aggregate reports preserve coherent rule dispositions and stale policy."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_policy_validation import (
    DesignLintReportPolicyIndex,
)
from kicad_tooling.hwrepo.design_lint_rule_models import DesignLintRuleCatalog

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.architecture]


def _finding(
    *,
    fingerprint: str | None = None,
    subject: str = "J1.7 / J2.7",
    evidence: dict[str, tuple[str, ...]] | None = None,
    mode: Literal["review", "block", "off"] = "review",
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"] = "OPEN",
    reason: str | None = None,
) -> DesignLintFinding:
    finding_evidence = evidence or {"pins": ("J1.7", "J2.7")}
    return DesignLintFinding(
        rule_id="connector.repeated_pin_function",
        fingerprint=fingerprint
        or finding_fingerprint(
            rule_id="connector.repeated_pin_function",
            subject=subject,
            evidence=finding_evidence,
        ),
        subject=subject,
        message="Repeated connector pins need review",
        evidence=finding_evidence,
        mode=mode,
        disposition=disposition,
        reason=reason,
    )


def _report(
    *,
    findings: tuple[DesignLintFinding, ...] = (),
    rule_overrides: tuple[DesignLintRuleOverride, ...] = (),
    stale_ignores: tuple[DesignLintIgnore, ...] = (),
    include_catalog: bool = True,
    catalog: DesignLintRuleCatalog | None = None,
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"] = "REVIEW",
) -> DesignLintReport:
    return DesignLintReport(
        status=status,
        project_id="synthetic-board",
        rule_catalog=(catalog if catalog is not None else rule_catalog())
        if include_catalog
        else None,
        findings=findings,
        rule_overrides=rule_overrides,
        stale_ignores=stale_ignores,
    )


def test_report_policy_index_resolves_only_serialized_policy_sources() -> None:
    rule_id = "connector.repeated_pin_function"
    override = DesignLintRuleOverride(
        rule_id=rule_id,
        mode="block",
        reason="The project requires review of repeated connector pins.",
    )
    catalog_index = DesignLintReportPolicyIndex(
        rule_catalog=rule_catalog(),
        rule_overrides=(),
        stale_ignores=(),
    )
    override_index = DesignLintReportPolicyIndex(
        rule_catalog=rule_catalog(),
        rule_overrides=(override,),
        stale_ignores=(),
    )
    catalog_free_index = DesignLintReportPolicyIndex(
        rule_catalog=None,
        rule_overrides=(),
        stale_ignores=(),
    )
    catalog_free_override_index = DesignLintReportPolicyIndex(
        rule_catalog=None,
        rule_overrides=(override,),
        stale_ignores=(),
    )

    assert catalog_index.expected_mode_for(rule_id) == "review"
    assert override_index.expected_mode_for(rule_id) == "block"
    assert override_index.override_for(rule_id) is override
    assert catalog_free_index.expected_mode_for(rule_id) is None
    assert catalog_free_override_index.expected_mode_for(rule_id) == "block"


def test_restored_report_without_catalog_does_not_claim_a_default_mode() -> None:
    report = _report(
        findings=(_finding(mode="block"),),
        include_catalog=False,
        status="FAIL",
    )

    assert report.rule_catalog is None
    assert report.findings[0].mode == "block"


def test_catalog_free_report_retains_legacy_override_provenance() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="block",
        reason="Legacy report fixture has no retained catalog.",
    )

    report = _report(include_catalog=False, rule_overrides=(override,))

    assert report.rule_catalog is None
    assert report.rule_overrides == (override,)


def test_report_rejects_override_absent_from_active_catalog() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="block",
        reason="This rule is absent from the retained power-only catalog.",
    )

    with pytest.raises(ValidationError, match="absent from the active catalog"):
        _report(
            catalog=rule_catalog(theme="power"),
            rule_overrides=(override,),
        )


def test_report_rejects_finding_mode_that_disagrees_with_catalog_default() -> None:
    with pytest.raises(ValidationError, match="mode does not match"):
        _report(findings=(_finding(mode="block"),))


def test_report_rejects_finding_evidence_changed_without_new_fingerprint() -> None:
    original = _finding()
    altered = _finding(
        fingerprint=original.fingerprint,
        evidence={"pins": ("J1.8", "J2.8")},
    )

    with pytest.raises(ValidationError, match="fingerprint must match its rule"):
        _report(findings=(altered,))


def test_report_rejects_rule_off_disposition_with_review_mode() -> None:
    with pytest.raises(ValidationError, match="off mode and RULE_OFF disposition"):
        _report(findings=(_finding(disposition="RULE_OFF"),))


def test_report_rejects_rule_off_finding_with_a_different_override_reason() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="off",
        reason="This exact topology is reviewed by the project.",
    )
    finding = _finding(
        mode="off",
        disposition="RULE_OFF",
        reason="A different decision was recorded.",
    )

    with pytest.raises(ValidationError, match="reason must match its rule override"):
        _report(findings=(finding,), rule_overrides=(override,))


def test_report_rejects_stale_ignore_that_matches_a_reported_finding() -> None:
    finding = _finding(disposition="IGNORED", reason="Reviewed exact finding")
    stale_ignore = DesignLintIgnore(
        rule_id="connector.repeated_pin_function",
        fingerprint=finding.fingerprint,
        reason="No longer observed by the project scan.",
    )

    with pytest.raises(ValidationError, match="stale ignores overlap reported findings"):
        _report(findings=(finding,), stale_ignores=(stale_ignore,))


def test_report_rejects_duplicate_policy_decisions() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="off",
        reason="Disable this repeated-pin comparison.",
    )
    ignore = DesignLintIgnore(
        rule_id=override.rule_id,
        fingerprint="b" * 64,
        reason="This exact fingerprint was reviewed.",
    )

    with pytest.raises(ValidationError, match="repeats rule override"):
        _report(rule_overrides=(override, override))
    with pytest.raises(ValidationError, match="repeats stale ignore"):
        _report(stale_ignores=(ignore, ignore))


def test_report_accepts_coherent_open_ignored_and_rule_off_findings() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="off",
        reason="Disable this repeated-pin comparison.",
    )
    review_report = _report(
        findings=(
            _finding(),
            _finding(
                subject="J1.8 / J2.8",
                disposition="IGNORED",
                reason="Reviewed against the connector interface map.",
            ),
        ),
        stale_ignores=(
            DesignLintIgnore(
                rule_id="connector.repeated_pin_function",
                fingerprint="e" * 64,
                reason="This fingerprint was not observed in the current scan.",
            ),
        ),
    )
    off_report = _report(
        findings=(
            _finding(
                subject="J3.1 / J4.1",
                mode="off",
                disposition="RULE_OFF",
                reason=override.reason,
            ),
        ),
        rule_overrides=(override,),
    )

    assert tuple(item.disposition for item in review_report.findings) == (
        "OPEN",
        "IGNORED",
    )
    assert off_report.findings[0].disposition == "RULE_OFF"
